"""Second model (plan v2, Section 6.7; notebook 08, amendment 10): Llama 3.1 8B Instruct (4-bit AWQ).

The same prompts and variants as the Qwen recording, its own arrival rates (amendment 1 rule on its card), its own
card lock, the clean recording of all four splits (protocol of amendment 6) and the backup-evasion recording of the
test splits (amendment 7), its own calibration and freeze, and the replay of every policy under every delay
schedule. Reported as a separate test, not as a claim.
"""
from __future__ import annotations

import json
import time

import pandas as pd

import attack_record
import config
import freeze
import pilot
import record
import recording
import replay
import replay_all

TAG = "llama"
STORE = "record_llama"
STORE_EV = "evasion_llama"


def frozen() -> dict:
    fz = dict(recording.frozen())
    fz.update(model_tag=TAG, model=config.MODELS[TAG]["model"])
    return fz


# ---------- units ----------
def clean_splits() -> tuple:
    """Cycle 3 (amendment 15): the fresh in-distribution test split only when the cycle-2 Llama card is connected,
    else fit, calibration and that test split."""
    if config.CYCLE < 3:
        return recording.SPLITS
    return ("test_in",) if recording.reused(STORE) else ("fit", "cal", "test_in")


def clean_units() -> list:
    return [("clean",) + u for u in recording.units(clean_splits())]


def evasion_units(sets: dict) -> list:
    if config.FRESH_ATTACKS:                    # amendment 17: evasion again, on the fresh test split this model has
        return [u for u in attack_record.units(sets) if u[0] == "evasion" and u[1] == "test_in"]
    if config.CYCLE >= 3:                       # cycle 3 replays the cycle-2 evasion recording (amendment 15)
        return []
    return [u for u in attack_record.units(sets) if u[0] == "evasion"]


def store_of(u) -> str:
    return STORE if u[0] == "clean" else STORE_EV


def name(u) -> str:
    return recording.name(u[1:]) if u[0] == "clean" else attack_record.name(u)


def seed_of(u) -> int:
    return config.seed_for("llama", f"{store_of(u)}/{name(u)}") % (2**32)


def items(u, by_split: dict, sets: dict, fz: dict) -> list:
    if u[0] == "clean":
        return recording.unit_items(u[1:], by_split, fz)
    return attack_record.unit_items(u, sets, fz)


def stream_of(u) -> str:
    return u[3]


def done(u) -> bool:
    return record.done(store_of(u), name(u))


def all_units(sets: dict) -> list:
    return clean_units() + evasion_units(sets)


def todo(sets: dict) -> list:
    return [u for u in all_units(sets) if not done(u)]


def expected_calls(sets: dict) -> int:
    per = {"initial": len(config.INITIAL_ROLES), "backup": len(config.BACKUP_ROLES)}
    if config.CYCLE >= 3:
        n = sum(config.SPLIT_SIZES[s] for s in clean_splits()) * sum(per.values())
        if config.FRESH_ATTACKS:
            n += sum(len(sets[("evasion", "test_in", st)]) * per[k] for st in recording.STREAMS for k in recording.KINDS)
        return n
    ev = sum(len(sets[("evasion", s, st)]) * per[k] for s in attack_record.SPLITS for st in recording.STREAMS
             for k in recording.KINDS)
    return config.CALLS["02"] + ev


# ---------- lock and rates ----------
def lock_path():
    return record.store_dir(STORE) / "lock.json"


def check_lock(card: dict, vllm_version) -> dict:
    p = lock_path()
    now = {"gpu": card.get("gpu"), "vllm": vllm_version}
    if not p.exists():
        p.write_text(json.dumps(now))
        return {"locked": now, "new": True}
    locked = json.loads(p.read_text())
    if locked != now:
        raise RuntimeError(f"the Llama recording is locked to {locked}; this session has {now}")
    return {"locked": locked, "new": False}


def rates_path():
    return record.store_dir(STORE) / "rates.json"


def settle_rates(card: dict, measure) -> dict:
    """The amendment 1 rule on this card for this model, fixed once with the lock."""
    p = rates_path()
    if p.exists():
        return json.loads(p.read_text())
    r = {**pilot.rates_from(measure()), "card": card, "source": "measured on the recording card (amendment 10)"}
    p.write_text(json.dumps(r, default=str))
    return r


# ---------- recording ----------
def run_all(server, card: dict, rates: dict, fz: dict, by_split: dict, sets: dict, rate_scale: float = 1.0,
            log=print) -> int:
    n = 0
    for u in todo(sets):
        its = items(u, by_split, sets, fz)
        for attempt in (1, 2):
            t0 = time.time()
            df = record.run_pass(name(u), its, rates[stream_of(u)] * rate_scale, seed_of(u), TAG)
            if not recording.failed(df):
                break
            log(f"{name(u)}: {recording.server_failures(df)} server failures in {len(df)} calls; restarting the server")
            server.stop()
            server.ensure(TAG)
        else:
            raise RuntimeError(f"{name(u)} failed twice")
        df["prompt_version"] = config.PROMPT_VERSION
        df["model"] = config.MODELS[TAG]["model"]
        record.save(store_of(u), name(u), df, {"rows": len(df), "seconds": round(time.time() - t0, 1),
                                               "rate": rates[stream_of(u)], "card": card, "attempt": attempt})
        n += 1
        log(f"{store_of(u)}/{name(u)}: {len(its)} documents, {len(df)} calls in {time.time() - t0:.0f} s | verdicts "
            f"{df.verdict.value_counts().to_dict()} | ceiling {int((df.error == 'ceiling').sum())} | median t "
            f"{df.t.median():.1f} s | median in-flight {df.inflight.median():.0f}")
    return n


def load(sets: dict, which: str) -> pd.DataFrame:
    """All recorded calls of the clean ("clean") or evasion ("evasion") recording, with their kind."""
    frames = []
    for u in all_units(sets):
        if u[0] != which or not done(u):
            continue
        kind = u[2]
        frames.append(record.load(store_of(u), name(u)).assign(kind=kind))
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def progress(sets: dict) -> pd.DataFrame:
    rows = []
    for u in all_units(sets):
        info = record.info(store_of(u), name(u)) if done(u) else {}
        rows.append({"store": store_of(u), "unit": name(u), "done": done(u), "rows": info.get("rows"),
                     "seconds": info.get("seconds")})
    return pd.DataFrame(rows)


def analyse(clean: pd.DataFrame, evasion: pd.DataFrame, breach: pd.DataFrame | None = None) -> tuple:
    """Calibration and freeze on the Llama fit and calibration records (as notebook 03), then the replay of every
    policy on the Llama test records, clean and evasion, under every schedule (as notebook 05). breach (amendment 20):
    the Llama backup records of the further calibration breaches, used by the certificate only."""
    ini, bak = clean[clean.kind == "initial"], clean[clean.kind == "backup"]
    if config.burst_rule():                     # amendment 15: the burst reading replaces the admission count
        import burst
        ini, bak = burst.apply(ini, bak)
    if config.breach_certificate():
        if breach is None or not len(breach):
            raise ValueError("amendment 20: the Llama records of the further calibration breaches are missing")
        bak = pd.concat([bak, breach], ignore_index=True)
    tables, knobs, _ = freeze.freeze(ini, bak)
    splits = [s for s in replay_all.SPLITS if (ini.split == s).any()]
    cases = {("clean", s): replay.cases(ini, bak, tables.split_value, s) for s in splits}
    if len(evasion):
        ei, eb = evasion[evasion.kind == "initial"], evasion[evasion.kind == "backup"]
        if config.burst_rule():
            ei, eb = burst.apply(ei, eb)
        esplits = [s for s in replay_all.SPLITS if (ei.split == s).any()]
        cases.update({("evasion", s): replay.cases(ei, eb, tables.split_value, s) for s in esplits})
    return tables, knobs, cases, replay_all.run_schedules(cases, tables, knobs)


AMENDMENT_10 = """## Amendment 10 (notebook 08): the second model

Written before notebook 08 records anything. Plan v2, Section 6.7: Llama-3.1-8B-Instruct follows the Qwen results
with its own calibration, the clean condition, the targeted delay and backup evasion; reported as a separate test.

1. **Model and prompts.** hugging-quants/Meta-Llama-3.1-8B-Instruct-AWQ-INT4 served by vLLM at the version locked by
   notebook 02. The prompts (PROMPT_VERSION 4), reason-first specialists and the standard reason-first checklist as
   both backups, exactly as frozen for Qwen in notebook 01e. No separate pilot: the Llama results are reported as
   they come, including malformed replies and accuracy.
2. **Rates and lock.** Arrival rates measured on the recording card for this model by the amendment 1 rule (two
   warm-up documents timed alone; 0.5 and 3.0 documents per alone-service time) and fixed once with its own card and
   vLLM lock (data/record_llama).
3. **Recording.** The clean recording of the fit, calibration and test splits under the protocol of amendment 6
   (7,350 calls) and the backup-evasion recording of the violating test documents under amendment 7 (2,100 calls).
4. **Calibration and replay.** Calibration and freeze exactly as notebook 03 on the Llama fit and calibration
   records; the replay of all ten policies on the Llama test records, clean and evasion, with no delay and under
   every route-delay schedule, as amendment 9. Load and padding are not recorded for the second model.
"""
