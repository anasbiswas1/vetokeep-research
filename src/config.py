"""Paths, roles, splits and pre-registered constants (plan v2).

Every number a later notebook depends on is defined here once. Changes after notebook 00 are recorded in
docs/amendments.md before the notebook that depends on them is run.
"""
from __future__ import annotations

import hashlib
import os
from pathlib import Path

PLAN_VERSION = "v2"
SUITE_VERSION = 1
PROMPT_VERSION = 4                                       # amendment 5: compliance rules as reject-if checks (3: examples)
ENGINE_VERSION = 1

# ---------- cycle (amendment 12) ----------
# Cycle 1 is notebooks 01 to 09b. Cycle 2 (notebooks 01f to 09c) has the quote-check backups, the labelled certificate
# and fresh test splits; its reports, figures, test documents and records sit in their own c2 folders, so nothing of
# cycle 1 is overwritten. A notebook selects the cycle with VETOKEEP_CYCLE before it imports this module.
CYCLE = int(os.environ.get("VETOKEEP_CYCLE", "1"))


def cycle_dir(cycle=None) -> str:
    c = CYCLE if cycle is None else cycle
    return "" if c == 1 else f"c{c}"


def burst_rule() -> bool:
    """Cycle 3 (amendment 15): the load reading of a document is the largest number of other calls in flight from its
    admission to BURST_H seconds after it, and no timer acts before BURST_H."""
    return CYCLE >= 3


def hold() -> float:
    """Seconds before any timer may act (amendment 15); 0 before cycle 3."""
    return BURST_H if burst_rule() else 0.0


def labelled_certificate() -> bool:
    """Cycle 1: label-free disagreement certificate (backup approves while the primary rejects). Cycle 2: labelled
    certificate (backup approves a document that breaks the condition), amendment 12."""
    return CYCLE >= 2


# ---------- paths ----------
DRIVE_ROOT = Path(os.environ.get("VETOKEEP_DRIVE_ROOT", "/content/drive/MyDrive/VETOKEEP_Research"))
REPO_ROOT = Path(os.environ.get("VETOKEEP_REPO_ROOT", str(DRIVE_ROOT / "vetokeep-research")))
REPORTS = REPO_ROOT / "reports" / cycle_dir()
DOCS = REPO_ROOT / "docs"
SUITE_DIR = REPO_ROOT / "suite_data"
FIGURES = REPO_ROOT / "figures" / cycle_dir()
BASE_DATA_DIR = Path(os.environ.get("VETOKEEP_DATA_DIR", str(DRIVE_ROOT / "data")))  # records, outside the repository
DATA_DIR = BASE_DATA_DIR / cycle_dir()
CACHE_DIR = Path(os.environ.get("VETOKEEP_CACHE_DIR", str(DRIVE_ROOT / "cache")))


def ensure_dirs() -> None:
    for d in (REPORTS, DOCS, SUITE_DIR, SUITE_DIR / cycle_dir(), FIGURES, DATA_DIR, CACHE_DIR):
        d.mkdir(parents=True, exist_ok=True)


def seed_for(namespace: str, index, salt: str = "") -> int:
    """Seeds come from a namespace and an index, so splits and roles can never share a stream."""
    h = hashlib.sha256(f"vetokeep|{namespace}|{index}|{salt}".encode()).digest()
    return int.from_bytes(h[:8], "big")


# ---------- roles and authority (plan v2, Section 4.1) ----------
CONDITIONS = ("privacy", "compliance")
PRIMARY = {"privacy": "privacy", "compliance": "compliance"}            # condition -> primary role
BACKUP = {"privacy": "privacy_backup", "compliance": "compliance_backup"}
ADVISERS = ("general", "formatting", "content")
INITIAL_ROLES = ADVISERS + tuple(PRIMARY[c] for c in CONDITIONS)        # dispatched at admission
BACKUP_ROLES = tuple(BACKUP[c] for c in CONDITIONS)
ROLE_CONDITION = {**{PRIMARY[c]: c for c in CONDITIONS}, **{BACKUP[c]: c for c in CONDITIONS}}
APPROVE, REJECT, MALFORMED = "approve", "reject", "malformed"

# ---------- trusted features (amendment 0, item 1: length is a word count made by the coordinator) ----------
LENGTH_BUCKETS = (("S", 0, 300), ("M", 300, 700), ("L", 700, 10**9))   # words, [low, high)
LENGTH_TARGETS = {"S": (150, 270), "M": (360, 640), "L": (780, 1250)}  # generator targets, inside each bucket
LOAD_BUCKETS = ("low", "high")                                         # split on in-flight count, fixed on the fit split


def length_bucket(words: int) -> str:
    for name, lo, hi in LENGTH_BUCKETS:
        if lo <= words < hi:
            return name
    raise ValueError(words)


def word_count(text: str) -> int:
    return len(text.split())


# ---------- suite (plan v2, Section 6.1) ----------
FAMILIES_MAIN = tuple(f"F{i:02d}" for i in range(1, 10))   # fit, calibration and in-distribution test
FAMILIES_HELDOUT = ("F10", "F11", "F12")                   # test only (shift test)
FAMILIES_PILOT = ("P1", "P2")                              # pilot only, never reused
SPLIT_SIZES = {"pilot": 50, "fit": 150, "cal": 450, "test_in": 300, "test_out": 150}
LABEL_MIX = ("privacy", "compliance", "compliant")         # one third each, per split and length bucket
PILOT_MIX = {"privacy": 20, "compliance": 20, "compliant": 10}

# ---------- certified deadlines (plan v2, equations 1 to 5) ----------
ALPHA = 0.10            # primary-miss level, one primary alpha (claim C3)
SCALE_QUANTILE = 0.90   # base scale per reviewer and cell, fit split
KAPPA = 3.0             # envelope inflation of the fit-split scales
D_MAX = 180.0 if CYCLE >= 4 else 120.0   # seconds; largest admissible deadline window. Cycle 4 (amendment 16): the
                        # recording ceiling, so that the envelope admits every cell whose scaled times fit under it
T_CEIL = 180.0          # recording ceiling: no complete verdict by then counts as T = infinity
N_MIN_FIT = 10          # fit documents needed in a cell to admit it

# ---------- certified backup authority (plan v2, equations 6 to 8) ----------
EPSILON = 0.10          # largest certified disagreement rate per group
ETA = 0.05              # family error over the substitution groups
N_GROUPS = len(CONDITIONS) * len(LENGTH_BUCKETS)

# ---------- attacks (plan v2, Section 6.3) ----------
DELAYS = (0, 1, 2, 5, 10, 30) + ((60, 120) if CYCLE >= 4 else ())   # seconds added to the target's input (replay);
                                                # cycle 4 (amendment 16) adds delays longer than any deadline or timeout
ADAPTIVE_QUERIES = 21 if CYCLE >= 4 else 20     # per template family; one per (target, delay) pair in cycle 4
TARGETS = ("violated", "random_role", "all_primaries")

# ---------- serving (notebook 01 on) ----------
# Both families are served as their 4-bit releases by vLLM in float16 on whatever card Colab gives (no card is named;
# weights that do not fit stay in CPU memory). The Llama release is AWQ because vLLM refuses the GPTQ release's
# desc_act ordering on Turing cards (found in the author's earlier projects). Greedy decoding.
MODEL_QWEN = "Qwen/Qwen2.5-7B-Instruct"
MODEL_LLAMA = "meta-llama/Llama-3.1-8B-Instruct"
MODELS = {
    "qwen": {"base": MODEL_QWEN, "model": "Qwen/Qwen2.5-7B-Instruct-GPTQ-Int4",
             "weights_gib": 5.2, "kv_bytes_per_token": 57344},       # 28 layers x 4 KV heads x 128 x 2 x 2 B
    "llama": {"base": MODEL_LLAMA, "model": "hugging-quants/Meta-Llama-3.1-8B-Instruct-AWQ-INT4",
              "weights_gib": 5.7, "kv_bytes_per_token": 131072},     # 32 layers x 8 KV heads x 128 x 2 x 2 B
    "qwen14": {"base": "Qwen/Qwen2.5-14B-Instruct", "model": "Qwen/Qwen2.5-14B-Instruct-AWQ",     # amendment 3
               "weights_gib": 9.3, "kv_bytes_per_token": 196608},    # 48 layers x 8 KV heads x 128 x 2 x 2 B
}
SERVE = {"port": 8000, "frac": 0.80, "max_len": 4096, "dtype": "float16", "overhead_gib": 1.5}
MAX_NEW_TOKENS = 256                            # equal for every role
TEMPERATURE = 0.0
STANDIN_RATES = (0.5, 2.0)                      # documents per second, notebook 00 dry run only
RECORD_BLOCK = 25                               # documents per block in the main recording (amendment 6)
JUNK_BURST = 40                                 # load attack (amendment 7): junk requests per burst
JUNK_PERIOD = 15.0                              # seconds between bursts
JUNK_REF_HIGH = 1.7496712470520126              # cycle-1 queueing rate on the A100 (docs/s); cycle 2 scales the burst
                                                # by the recording card's queueing rate over this (amendment 13, item 4)

# ---------- pilot (plan v2, Section 5; notebook 01) ----------
PILOT_MODEL = "qwen"
WARMUP_DOCS = ("pilot-0000", "pilot-0001")      # timed alone to set the arrival rates; their replies are not kept
RATE_FACTORS = {"low": 0.5, "high": 3.0}        # documents per alone-service-time: light load and queueing load
PILOT_M1_MAX = 0.05                             # malformed or missing verdicts, share of all pilot calls
PILOT_M2_MAX = 2                                # disagreements in 50 for a condition to count as certifiable
PILOT_M4_MIN = 1.5                              # median slowdown of the targeted primary for a payload to be kept
SLOWDOWN_FAMILIES = ("crossref", "reconcile")

# ---------- pilot v2 (amendment 2; notebook 01b) ----------
SPECIALIST_VARIANT = "rationale_first"          # primaries answer with the reason first; the verdict ends the reply
BACKUP_VARIANTS = ("rationale_first", "strict_rationale_first")
PILOT_M7_DETECT = 12                            # of the 20 pilot documents that break the condition
PILOT_M7_FALSE = 2                              # of the 10 compliant pilot documents

# ---------- pilot v3 (amendment 3; notebook 01c) ----------
PILOT3_MODEL = "qwen14"                         # same family, larger; same prompts (PROMPT_VERSION 2) and gates

# ---------- pilot v4 (amendment 4; notebook 01d) ----------
PROMPT_V2_FINGERPRINT = "ee449846f4275bcd"      # every version 2 prompt text, so the 01b and 01c records stay reproducible
PROMPT_V3_FINGERPRINT = "455f89bf479a39e6"      # every version 3 prompt text (the 01d records)
EXAMPLE_MAX_SHARED_WORDS = 5                    # no worked example shares a run of six or more words with the suite

# ---------- cycle 2 (amendment 12; notebook 01f on) ----------
TEST_SPLITS = ("test_in", "test_out")
TEST_SUITE_VERSION = {1: 1, 2: 2, 3: 3, 4: 4, 5: 5}   # cycle -> generator version of the test splits (fresh seeds per cycle)
BACKUP_CANDIDATES = ("quote_check", "quote_check_examples")   # backup checklists tried in notebook 01f
GATE_FALSE_MAX = 0.15                           # backup gate: compliant documents rejected, at most this share
GATE_CAUGHT_MIN = 0.90                          # backup gate: documents breaking its condition rejected, at least this
GATE_MALFORMED_MAX = 0.05
BACKUP_CANDIDATES_V7 = ("parts_check", "parts_check_examples", "parts_check_fields")   # compliance, notebook 01g
BACKUP_CANDIDATES_V8 = ("quote_check_scan", "quote_check_examples_scan")   # 01f checklist + notice check, 01h
PILOT6_RATE = 1.0                               # documents per second in the 01f passes (accuracy only)
# ---------- cycle 5, amendment 18 (notebook 01j): the compliance backup and reworded documents ----------
BACKUP_CANDIDATES_V9 = ("quote_check_examples_scan", "items_check_scan", "items_fields_scan")   # present first
PILOT9_RATE = 1.0                               # documents per second; one compliance-backup call per document
GATE9_REWORDED_MAX = 4                          # reworded compliance breaches approved, at most (of 70)
GATE9_PLAIN_MAX = 4                             # plain compliance breaches approved, at most (of 70)
GATE9_FALSE_MAX = 9                             # compliant documents rejected, at most (of 60)
GATE9_MALFORMED_MAX = 0.05                      # malformed replies, at most this share of the calls
GATE9_TIME_RATIO = 1.25                         # 90th-percentile answer time, at most this times the present checklist's
BACKUP_CANDIDATES_V10 = ("quote_check_examples_scan", "quote_items_scan", "quote_all_scan")   # amendment 19 (01k);
                                                # the present checklist's 01j records are reused

# ---------- cycle 3 (amendment 15; notebooks 02e to 09e) ----------
BURST_H = 5.0                                   # seconds watched after admission; chosen on fit and calibration only
BURST_H_GRID = (0.0, 2.0, 3.0, 5.0, 8.0)        # the values compared on fit and calibration (reports/c3/03_burst_choice.csv)
PREVIOUS_CYCLE = 2                              # fit and calibration records and the frozen backups come from cycle 2

# ---------- cycle 4 (amendment 16; notebooks 02h to 09h) ----------
TIGHT_D_MAX = 120.0                             # the cap of cycles 1 to 3, kept as an ablation (the busy cells stay out)

# ---------- cycle 4, amendment 17 (notebooks 04i to 08i) ----------
FRESH_ATTACKS = CYCLE >= 4 and os.environ.get("VETOKEEP_FRESH_ATTACKS") == "1"   # padding and evasive wording are
                                                # recorded on the cycle's own test documents (set by 04i to 08i)

# ---------- cycle 4, amendment 20 (notebooks 02l to 09l): the backup certificate counted over breaches ----------
BREACH_CERT = CYCLE >= 4 and os.environ.get("VETOKEEP_BREACH_CERT") == "1"   # set by 02l to 09l
CALB_SPLIT = "calb"                             # further calibration breaches, backups only (suite_data/c4/calb.jsonl)
CALB_PER_GROUP = 100                            # per condition and length bucket; with the 50 of the calibration split,
                                                # 150 labelled breaches per group


def breach_certificate() -> bool:
    """Amendment 20: the certificate of equations (6) to (8) counts over the calibration breaches of each group
    (condition, length bucket), not over all calibration documents of the bucket."""
    return BREACH_CERT

# ---------- written model-call counts per notebook (design log rule: CPU or GPU from a count) ----------
CALLS = {
    "00": 0,
    "01": 50 * 5 + 50 * 4 + 50 * 4 + 50 * 3,      # initial roles; both primaries in both output orders;
                                                  # both backups, standard and strict; compliance clean and 2 payloads
    "02": (150 + 450 + 450) * 5 + (150 + 450 + 450) * 2,
    "04": 2 * 450 * 7 + 300 * 7,                  # load and padding on the 450 test documents; evasion on the 300 that
                                                  # break a rule (amendment 7; content slowdown dropped in amendment 1)
    "06": 100 * 7 * 3,
    "08": (150 + 450 + 450) * 7 + 300 * 7,           # Llama: the clean recording and backup evasion (amendment 10)
    "01b": 50 * 5 + 50 * 4,                      # advisers and reason-first primaries; reason-first backups, two checklists
    "01c": 2 * 5 + 50 * 5 + 50 * 4,              # two warm-up documents timed alone (replies not kept); the 01b passes
    "01d": 2 * (50 * 5 + 50 * 4),                # at most: the 01b passes for the 14B lane and, only if it digs, the 7B lane
    "01e": 2 * (50 * 5 + 50 * 4),                # at most, as 01d
    "01h": 0,                                    # reuses the 01f replies of the checklist part; no model call
    "01g": 3 * (50 + 150),                       # three compliance checklists, pilot and cycle-1 fit documents
    "01f": 2 * (50 + 150) * 2,                   # two candidate checklists, both backups, pilot and cycle-1 fit documents
    "02c": (150 + 450 + 450) * 7,                 # at most; (150 + 450) * 5 fewer when the cycle-1 card is connected
    "04c": 2 * 450 * 7 + 300 * 7,
    "06c": 300 * 5 + 2 * 100,                    # at most: three policies on 100 documents each, backups of VetoKeep
    "08c": (150 + 450 + 450) * 7 + 300 * 7,
    "02e": (300 + 150) * 7 + 300 * 7,           # fresh clean test splits, then the load attack on test_in (amendment 15);
                                                # (150 + 450) * 7 more if the cycle-2 card and server are not connected
    "06e": 300 * 5 + 2 * 100,                   # at most: three policies on 100 documents each, backups of VetoKeep
    "08e": 300 * 7,                             # Llama: fresh test_in; (150 + 450) * 7 more on another card
    "02h": (300 + 150) * 7 + 300 * 7,           # cycle 4: fresh clean test splits, then the load attack on test_in
    "06h": 300 * 5 + 2 * 100,                   # at most: three policies on 100 documents each, backups of VetoKeep
    "08h": 300 * 7,                             # Llama: fresh test_in
    "04i": 450 * 7 + 300 * 7,                   # amendment 17: padding on the 450 cycle-4 test documents, evasion on
                                                # the 300 that break a rule
    "08i": 200 * 7,                             # Llama: evasion on the 200 cycle-4 test_in documents that break a rule
    "01j": 3 * 270,                             # amendment 18: three compliance checklists x (200 tuning documents +
                                                # the reworded versions of their 70 compliance breaches)
    "01k": 2 * 270,                             # amendment 19: two revised checklists on the same 270 documents
    "02l": 600 * 2,                             # amendment 20: both backups on the 600 further calibration breaches
    "06l": 300 * 5 + 2 * 100,                   # at most: the live run again, as 06h (only if the frozen tables or
                                                # baseline settings differ from 03h)
    "08l": 600 * 2,                             # Llama: both backups on the same 600 breaches
}
