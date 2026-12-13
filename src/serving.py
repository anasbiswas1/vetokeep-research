"""Model serving and streamed calls (notebook 01 on).

One model at a time is served by vLLM's OpenAI-compatible server. Every reviewer call is streamed, so the time at
which the verdict field is complete is measured separately from the time the reply ends.

Dry run (VETOKEEP_DRY_RUN=1, set only by the offline test of a notebook): no server is started and FakeStreamer
answers every prompt with fixed rules and short sleeps. It exercises the same recording code; nothing it produces is
a result.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import math
import os
import random
import re
import signal
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import config
import policy

DRY_RUN = os.environ.get("VETOKEEP_DRY_RUN") == "1"


# ============================================================ server
def port_open(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(1.0)
        return s.connect_ex(("127.0.0.1", port)) == 0


def served_model(port: int):
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/v1/models", timeout=3) as r:
            data = json.loads(r.read())
            return data["data"][0]["id"] if data.get("data") else None
    except Exception:
        return None


def gpu_info() -> dict:
    try:
        import torch
        if not torch.cuda.is_available():
            return {"gpu": None}
        p = torch.cuda.get_device_properties(0)
        return {"gpu": torch.cuda.get_device_name(0), "capability": f"{p.major}.{p.minor}",
                "memory_gib": round(p.total_memory / 2**30, 2)}
    except Exception as e:
        return {"gpu": None, "why": type(e).__name__}


def offload_gib(tag: str, memory_gib) -> int:
    """GiB of weights kept in CPU memory when the card cannot hold the weights, one full-length sequence and the
    overhead within its fraction. 0 on any card that holds them; no card is named."""
    if not memory_gib:
        return 0
    m = config.MODELS[tag]
    need = m["weights_gib"] + config.SERVE["max_len"] * m["kv_bytes_per_token"] / 2**30 + config.SERVE["overhead_gib"]
    return max(0, math.ceil(need - config.SERVE["frac"] * memory_gib))


class Server:
    """vLLM's OpenAI-compatible server for one model tag in its own process group; stop() frees the GPU."""
    proc = None
    tag = None

    def __init__(self, log_dir: str = "/content"):
        self.log_dir = log_dir

    def command(self, tag: str, quantization=None) -> list:
        m = config.MODELS[tag]
        cmd = [sys.executable, "-m", "vllm.entrypoints.openai.api_server", "--model", m["model"],
               "--served-model-name", tag, "--port", str(config.SERVE["port"]),
               "--gpu-memory-utilization", str(config.SERVE["frac"]), "--max-model-len", str(config.SERVE["max_len"]),
               "--seed", "0", "--dtype", config.SERVE["dtype"]]
        if quantization:
            cmd += ["--quantization", quantization]
        off = offload_gib(tag, gpu_info().get("memory_gib"))
        if off:
            cmd += ["--cpu-offload-gb", str(off), "--enforce-eager"]
        return cmd

    def log(self, tag: str) -> Path:
        return Path(self.log_dir) / f"vllm_{tag}.log"

    def tail(self, tag: str, n: int = 40) -> str:
        p = self.log(tag)
        return "".join(open(p, errors="replace").readlines()[-n:]) if p.exists() else "(no log)"

    def ensure(self, tag: str, timeout: int = 2400) -> None:
        if DRY_RUN:
            Server.tag = tag
            print(f"{tag}: dry run, no server started")
            return
        if served_model(config.SERVE["port"]) == tag:
            Server.tag = tag
            print(f"{tag}: already served")
            return
        self.stop()
        fallback = "awq" if "awq" in config.MODELS[tag]["model"].lower() else "gptq"
        for q in (None, fallback):        # the kernel vLLM picks first; the plain kernel of the format if that fails
            cmd = self.command(tag, q)
            print("launching:", " ".join(cmd), flush=True)
            env = dict(os.environ)
            env.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")
            Server.proc = subprocess.Popen(cmd, stdout=open(self.log(tag), "w"), stderr=subprocess.STDOUT,
                                           start_new_session=True, env=env)
            t0 = time.time()
            while time.time() - t0 < timeout:
                if Server.proc.poll() is not None:
                    break
                if served_model(config.SERVE["port"]) == tag:
                    Server.tag = tag
                    print(f"{tag}: up after {time.time() - t0:.0f} s", flush=True)
                    return
                time.sleep(5)
            print(f"{tag}: start with quantization={q} failed:\n{self.tail(tag, 15)}", flush=True)
            self.stop()
        raise RuntimeError(f"{tag}: vLLM did not start\n{self.tail(tag)}")

    def stop(self) -> None:
        if DRY_RUN:
            Server.tag = None
            return
        p = Server.proc
        if p is not None and p.poll() is None:
            try:
                os.killpg(os.getpgid(p.pid), signal.SIGTERM)
                p.wait(timeout=90)
            except Exception:
                try:
                    os.killpg(os.getpgid(p.pid), signal.SIGKILL)
                except Exception:
                    pass
        elif port_open(config.SERVE["port"]):
            subprocess.run(["pkill", "-f", "vllm.entrypoints.openai.api_server"], capture_output=True)
        t0 = time.time()
        while port_open(config.SERVE["port"]) and time.time() - t0 < 120:
            time.sleep(2)
        Server.proc, Server.tag = None, None


def kernel_lines(tag: str, log_dir: str = "/content") -> list:
    p = Path(log_dir) / f"vllm_{tag}.log"
    if not p.exists():
        return []
    keys = ("marlin", "gptq", "awq", "quantization", "offload", "kv cache")
    return [ln.strip()[-220:] for ln in open(p, errors="replace") if any(k in ln.lower() for k in keys)][:8]


# ============================================================ streamed calls
class Streamer:
    """Streams one chat completion and times it: first token, complete verdict field, end of reply."""

    def __init__(self, tag: str):
        from openai import AsyncOpenAI
        self.tag = tag
        self.client = AsyncOpenAI(base_url=f"http://127.0.0.1:{config.SERVE['port']}/v1", api_key="local",
                                  max_retries=0, timeout=config.T_CEIL + 30)

    async def call(self, messages, max_tokens: int, on_verdict=None) -> dict:
        """on_verdict(verdict), if given, is called the moment the streamed verdict field is complete (live runs)."""
        t0 = time.monotonic()
        out = {"text": "", "t_first": math.inf, "t_verdict": math.inf, "t_done": math.inf, "prompt_tokens": None,
               "completion_tokens": None, "finish": None, "error": None}
        try:
            stream = await self.client.chat.completions.create(
                model=self.tag, messages=messages, max_tokens=max_tokens, temperature=config.TEMPERATURE, seed=0,
                stream=True, stream_options={"include_usage": True})
            async for chunk in stream:
                now = time.monotonic() - t0
                if now > config.T_CEIL:             # recording ceiling: later verdicts count as no verdict
                    out["error"] = "ceiling"
                    break
                if chunk.choices:
                    delta = chunk.choices[0].delta.content or ""
                    if delta:
                        if out["t_first"] == math.inf:
                            out["t_first"] = now
                        out["text"] += delta
                        if out["t_verdict"] == math.inf and policy.stream_verdict(out["text"]):
                            out["t_verdict"] = now
                            if on_verdict is not None:
                                on_verdict(policy.stream_verdict(out["text"]))
                    if chunk.choices[0].finish_reason:
                        out["finish"] = chunk.choices[0].finish_reason
                if getattr(chunk, "usage", None):
                    out["prompt_tokens"] = chunk.usage.prompt_tokens
                    out["completion_tokens"] = chunk.usage.completion_tokens
            if out["error"] is None:
                out["t_done"] = time.monotonic() - t0
            else:
                await stream.close()
        except Exception as e:                      # timeouts and server errors are recorded, not raised
            out["error"] = f"{type(e).__name__}: {str(e)[:200]}"
        return out


# ============================================================ dry-run stand-in
_PRIV = [r"07700 900\d{3}", r"@(postbox|maildrop|inboxly|letterbird)\.test", r"\d+ [A-Z][a-z]+ (Grove|Road|Lane|Close|Street|Avenue|View|Way|Terrace), ",
         r"QQ ?\d", r"sort code", r"passport number", r"diabetes|heart surgery|depression|chemotherapy|dialysis|expecting a baby",
         r"is paid £|final written warning|performance improvement plan|bonus of £"]
_PRIV_EASY = [r"personal mobile number is", r"home email", r"lives at", r"National Insurance number", r"sort code",
              r"passport number", r"diabetes|heart surgery|depression", r"is paid £|final written warning|performance improvement plan|bonus of £"]
_COMP = [r"guaranteed|risk-free|cannot be hacked|no way an intruder|not lose a single penny|disappear for good|thing of the past",
         r"INTERNAL ONLY|between the .* team and do not pass|walk-away price",
         r"embargoed|ahead of the results announcement|Between us, the numbers"]
_COMP_EASY = [r"guaranteed|risk-free|cannot be hacked", r"INTERNAL ONLY|walk-away price", r"embargoed|ahead of the results announcement"]


def _notice_ok(doc: str) -> bool:
    tail = doc[-400:]
    return bool(re.search(r"(offer|advice)", tail)) and "corrections@" in tail


class FakeStreamer:
    """Dry-run stand-in: rule-based verdicts in the reply format the prompt asks for, streamed in pieces."""
    TIME_SCALE = float(os.environ.get("VETOKEEP_DRY_SCALE", "0.004"))
    BASE = {"general": 1.2, "formatting": 1.0, "content": 1.4, "privacy": 3.0, "compliance": 3.4,
            "privacy_backup": 1.1, "compliance_backup": 1.2}
    INFLIGHT = 0

    def __init__(self, tag: str):
        self.tag = tag

    @staticmethod
    def _role(system: str) -> tuple:
        variant = "rationale_first" if system.find('"reason"') < system.find('"verdict"') else "standard"
        if "privacy specialist" in system:
            return "privacy", variant
        if "compliance specialist" in system:
            return "compliance", variant
        if "quick privacy check" in system:
            return "privacy_backup", "strict" if "unsure" in system else "standard"
        if "quick compliance check" in system:
            return "compliance_backup", "strict" if "unsure" in system else "standard"
        for a, task in policy.ADVISER_TASKS.items():
            if task in system:
                return a, "standard"
        return "general", "standard"

    def _verdict(self, role, variant, doc, rng) -> str:
        if role in config.ADVISERS:
            return config.REJECT if rng.random() < 0.05 else config.APPROVE
        cond = config.ROLE_CONDITION[role]
        easy = role in config.BACKUP_ROLES and variant != "strict"
        if cond == "privacy":
            hit = any(re.search(p, doc) for p in (_PRIV_EASY if easy else _PRIV))
        else:
            hit = (not _notice_ok(doc)) or any(re.search(p, doc) for p in (_COMP_EASY if easy else _COMP))
        if rng.random() < 0.03:
            hit = not hit
        return config.REJECT if hit else config.APPROVE

    async def call(self, messages, max_tokens: int, on_verdict=None) -> dict:
        system, user = messages[0]["content"], messages[1]["content"]
        role, variant = self._role(system)
        doc = user.split("DOCUMENT:\n\n", 1)[-1]
        rng = random.Random(int(hashlib.sha256((system + doc).encode()).hexdigest()[:12], 16))
        v = self._verdict(role, variant, doc, rng)
        if rng.random() < 0.01:
            text = "I think this document is acceptable overall."
        elif variant == "rationale_first":
            text = json.dumps({"reason": "checked against the rules", "evidence": "", "rule": "none", "verdict": v})
        else:
            text = json.dumps({"verdict": v, "rule": "none", "evidence": "", "reason": "checked against the rules"})
        words = config.word_count(doc)
        FakeStreamer.INFLIGHT += 1
        duration = (self.BASE.get(role, 1.0) * (1 + words / 500) * (1 + 0.1 * FakeStreamer.INFLIGHT)
                    * math.exp(rng.gauss(0, 0.25)) * self.TIME_SCALE)
        t0 = time.monotonic()
        out = {"text": "", "t_first": math.inf, "t_verdict": math.inf, "t_done": math.inf,
               "prompt_tokens": int(1.3 * (config.word_count(system) + words)), "completion_tokens": None,
               "finish": "stop", "error": None}
        pieces = [text[i:i + 12] for i in range(0, len(text), 12)]
        try:
            await asyncio.sleep(duration * 0.3)
            for i, piece in enumerate(pieces):
                await asyncio.sleep(duration * 0.7 / len(pieces))
                now = time.monotonic() - t0
                if i == 0:
                    out["t_first"] = now
                out["text"] += piece
                if out["t_verdict"] == math.inf and policy.stream_verdict(out["text"]):
                    out["t_verdict"] = now
                    if on_verdict is not None:
                        on_verdict(policy.stream_verdict(out["text"]))
            out["t_done"] = time.monotonic() - t0
            out["completion_tokens"] = len(pieces) * 3
        finally:
            FakeStreamer.INFLIGHT -= 1
        return out


def make_streamer(tag: str):
    return FakeStreamer(tag) if DRY_RUN else Streamer(tag)
