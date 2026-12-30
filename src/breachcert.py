"""Amendment 20 (cycle 4, notebooks 02l to 09l): the backup certificate counted over breaches.

The certificate of amendment 12 counted, per condition c and length bucket l, the calibration documents of l that
break c and that the backup of c approves, over all calibration documents of l (150, of which 50 break c). It bounded
a share of documents. An attacker sends breaches, so the share that bounds its success is the share of the breaches
of c that the backup approves. Amendment 20 counts over breaches. With 50 breaches per group the exact limit cannot
certify a group with even one approval at epsilon 0.1, so 100 further calibration breaches per group are generated
(split calb, 600 documents, both backups recorded on them under the protocol of amendment 6), which gives 150 labelled
breaches per group. Only the backups' verdicts on these documents are used: the deadlines, backup windows, envelope
and load boundary keep the calibration split.
"""
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

import pandas as pd

import config
import record
import recording
import suite

REPO = Path(__file__).resolve().parents[1]
SPLIT = config.CALB_SPLIT
STORE = "calb"                       # Qwen, data/c4/calb
STORE_LLAMA = "calb_llama"           # Llama, data/c4/calb_llama
LABELS = config.CONDITIONS           # breaches only
BLOCK = config.RECORD_BLOCK
KEEP = ["kind", "pass", "split", "stream", "block", "doc_id", "family", "bucket", "label", "rule", "form", "words",
        "rate", "inflight", "inflight_call", "t_arrival", "role", "variant", "verdict", "rule_cited", "t", "t_first",
        "t_done", "prompt_tokens", "completion_tokens", "finish", "error", "prompt_version", "model", "reply"]


# ---------- the further calibration breaches ----------
def plan() -> list:
    """(family, bucket, label) for each of the 600 documents: 100 per (length bucket, condition), the nine main
    families in turn, in a seeded order, as suite.plan_split does for the calibration split."""
    buckets = [b for b, _, _ in config.LENGTH_BUCKETS]
    rows = [(b, lab) for b in buckets for lab in LABELS for _ in range(config.CALB_PER_GROUP)]
    order = sorted(range(len(rows)), key=lambda i: config.seed_for(SPLIT, f"order|{i}"))
    fams = config.FAMILIES_MAIN
    return [(fams[j % len(fams)], *rows[i]) for j, i in enumerate(order)]


def build() -> list:
    """The documents, made by the generator of the calibration split (suite.make_doc, generator version 1) with
    seeds of their own (split name calb): ids calb-0000 to calb-0599."""
    return [suite.make_doc(SPLIT, i, fam, b, lab, 1) for i, (fam, b, lab) in enumerate(plan())]


def path() -> Path:
    return REPO / "suite_data" / config.cycle_dir() / f"{SPLIT}.jsonl"


def earlier_shas() -> set:
    """Every clean document of every split and cycle in suite_data."""
    out = set()
    for p in sorted((REPO / "suite_data").rglob("*.jsonl")):
        if p.name != f"{SPLIT}.jsonl":
            out |= {d.sha for d in suite.load(p)}
    return out


def write() -> dict:
    """suite_data/c4/calb.jsonl, written once (a later run must find the same documents), checked against every
    other document of the suite."""
    docs = build()
    p = path()
    p.parent.mkdir(parents=True, exist_ok=True)
    if p.exists():
        if [d.sha for d in suite.load(p)] != [d.sha for d in docs]:
            raise RuntimeError(f"{p} exists with other documents; the calibration breaches are written once")
        sha = hashlib.sha256(p.read_bytes()).hexdigest()[:16]
    else:
        sha = suite.save(docs, p)
    shared = len({d.sha for d in docs} & earlier_shas())
    g = pd.DataFrame([{"bucket": d.bucket, "label": d.label, "rule": d.rule, "family": d.family} for d in docs])
    return {"documents": len(docs), "sha256_16": sha, "shared_with_other_documents": shared,
            "unique_texts": len({d.sha for d in docs}),
            "per_group": {f"{lab}|{b}": int(((g.label == lab) & (g.bucket == b)).sum())
                          for lab in LABELS for b, _, _ in config.LENGTH_BUCKETS},
            "per_rule": g.rule.value_counts().sort_index().to_dict(),
            "per_family": g.family.value_counts().sort_index().to_dict()}


def rule_mix(docs_calb: list, docs_cal: list) -> pd.DataFrame:
    """Description: rules and surface forms of the breaches, calibration split against the further breaches."""
    rows = []
    for src, docs in (("cal", docs_cal), (SPLIT, docs_calb)):
        for d in docs:
            if d.label in LABELS:
                rows.append({"source": src, "label": d.label, "bucket": d.bucket, "rule": d.rule, "form": d.form})
    df = pd.DataFrame(rows)
    return (df.groupby(["label", "rule", "form", "source"]).size().unstack("source", fill_value=0)
            .reset_index().rename_axis(None, axis=1))


# ---------- the backup pass on them (protocol of amendment 6: streams, blocks of 25, Poisson arrivals) ----------
def units() -> list:
    """("calb", "backup", stream, block): light and queueing blocks alternating."""
    per = {s: len(v) for s, v in recording.stream_docs(build()).items()}
    out = []
    for b in range(max(recording.n_blocks(n) for n in per.values())):
        for s in recording.STREAMS:
            if b < recording.n_blocks(per[s]):
                out.append((SPLIT, "backup", s, b))
    return out


def name(u) -> str:
    return recording.name(u)


def seed_of(u, store: str) -> int:
    return config.seed_for(store, name(u)) % (2**32)


def done(u, store: str) -> bool:
    return record.done(store, name(u))


def todo(store: str) -> list:
    return [u for u in units() if not done(u, store)]


def items(u, docs: list, fz: dict) -> list:
    return recording.unit_items(u, {SPLIT: docs}, fz)


def run_all(server, card: dict, rates: dict, fz: dict, tag: str, store: str, docs: list, rate_scale: float = 1.0,
            log=print) -> int:
    n = 0
    for u in todo(store):
        its = items(u, docs, fz)
        for attempt in (1, 2):
            t0 = time.time()
            df = record.run_pass(name(u), its, rates[u[2]] * rate_scale, seed_of(u, store), tag)
            if not recording.failed(df):
                break
            log(f"{name(u)}: {recording.server_failures(df)} server failures in {len(df)} calls; restarting the server")
            server.stop()
            server.ensure(tag)
        else:
            raise RuntimeError(f"{name(u)} failed twice")
        df["prompt_version"] = config.PROMPT_VERSION
        df["model"] = config.MODELS[tag]["model"]
        record.save(store, name(u), df, {"rows": len(df), "seconds": round(time.time() - t0, 1),
                                         "rate": rates[u[2]], "card": card, "attempt": attempt})
        n += 1
        log(f"{store}/{name(u)}: {len(its)} documents, {len(df)} calls in {time.time() - t0:.0f} s | verdicts "
            f"{df.verdict.value_counts().to_dict()} | ceiling {int((df.error == 'ceiling').sum())} | median t "
            f"{df.t.median():.1f} s | median in-flight {df.inflight.median():.0f}")
    return n


def load(store: str) -> pd.DataFrame:
    frames = [record.load(store, name(u)) for u in units() if done(u, store)]
    if not frames:
        return pd.DataFrame(columns=KEEP)
    return pd.concat(frames, ignore_index=True).assign(kind="backup")


def progress(store: str) -> pd.DataFrame:
    rows = []
    for u in units():
        info = record.info(store, name(u)) if done(u, store) else {}
        rows.append({"store": store, "unit": name(u), "stream": u[2], "block": u[3], "done": done(u, store),
                     "rows": info.get("rows"), "seconds": info.get("seconds")})
    return pd.DataFrame(rows)


def report(df: pd.DataFrame) -> pd.DataFrame:
    """The records in the column layout of reports/c4/02_records.csv, replies cut to 200 characters."""
    return (df.reindex(columns=KEEP).assign(reply=lambda d: d.reply.astype(str).str[:200])
            .sort_values(["doc_id", "role"], kind="stable").reset_index(drop=True))


def complete(df: pd.DataFrame) -> dict:
    n = len(build())
    per_doc = df.groupby("doc_id").role.nunique() if len(df) else pd.Series(dtype=int)
    return {"documents": int(df.doc_id.nunique()) if len(df) else 0, "calls": int(len(df)),
            "complete_docs": int((per_doc == len(config.BACKUP_ROLES)).sum()),
            "ok": bool(len(df) == n * len(config.BACKUP_ROLES) and (per_doc == len(config.BACKUP_ROLES)).sum() == n)}


def approvals(cal_bak: pd.DataFrame, calb_bak: pd.DataFrame) -> pd.DataFrame:
    """Per group: breaches of the group's condition and those its backup approves, in the calibration split, in the
    further breaches and together (the count of the certificate)."""
    rows = []
    for c in config.CONDITIONS:
        for b, _, _ in config.LENGTH_BUCKETS:
            row = {"condition": c, "bucket": b}
            for src, df in (("cal", cal_bak), (SPLIT, calb_bak)):
                g = df[(df.role == config.BACKUP[c]) & (df.label == c) & (df.bucket == b)]
                row[f"breaches_{src}"] = int(len(g))
                row[f"approved_{src}"] = int((g.verdict == config.APPROVE).sum())
                row[f"malformed_{src}"] = int((g.verdict == config.MALFORMED).sum())
            row["breaches"] = row["breaches_cal"] + row[f"breaches_{SPLIT}"]
            row["approved"] = row["approved_cal"] + row[f"approved_{SPLIT}"]
            rows.append(row)
    return pd.DataFrame(rows)


# ---------- comparisons with the frozen cycle-4 tables ----------
def close(x, y, tol=1e-9) -> bool:
    """Equal up to rounding in the last digits (None equals None)."""
    if isinstance(x, dict):
        return isinstance(y, dict) and set(x) == set(y) and all(close(x[k], y[k], tol) for k in x)
    if isinstance(x, list):
        return isinstance(y, list) and len(x) == len(y) and all(close(a, b, tol) for a, b in zip(x, y))
    if isinstance(x, float) or isinstance(y, float):
        return x == y or (x is not None and y is not None and abs(float(x) - float(y)) <= tol * max(1.0, abs(float(x))))
    return x == y


TABLE_KEYS = ("split_value", "q_primary", "q_backup", "admitted", "lambda", "deadline", "lambda_backup", "backup_window")


def tables_versus(old: dict, new: dict) -> dict:
    """Everything but the certificate must equal the frozen tables of 03h (amendment 20, item 3)."""
    same = {k: close(old[k], new[k]) for k in TABLE_KEYS}
    cert = []
    for o, n in zip(old["certificate"], new["certificate"]):
        assert (o["condition"], o["bucket"]) == (n["condition"], n["bucket"])
        cert.append({"group": f"{o['condition']}|{o['bucket']}",
                     "per_document": {k: o[k] for k in ("disagree", "n", "upper", "certified")},
                     "per_breach": {k: n[k] for k in ("disagree", "n", "upper", "certified")}})
    certified_old = sorted(c["group"] for c in cert if c["per_document"]["certified"])
    certified_new = sorted(c["group"] for c in cert if c["per_breach"]["certified"])
    return {"same_except_certificate": same, "all_same_except_certificate": all(same.values()),
            "certificate": cert, "certified_03h": certified_old, "certified_now": certified_new,
            "certified_groups_changed": certified_old != certified_new}


def knobs_versus(old: dict, new: dict) -> dict:
    keys = sorted(set(old) | set(new))
    return {"03h": {k: old.get(k) for k in keys}, "now": {k: new.get(k) for k in keys},
            "changed": sorted(k for k in keys if not close(old.get(k), new.get(k)))}


def live_needed(versus: dict, knobs: dict) -> bool:
    """The live run is repeated when the decisions it makes could differ from 06h: other certified groups or other
    baseline settings (the tables are otherwise checked equal)."""
    return bool(versus["certified_groups_changed"] or knobs["changed"])


# ---------- the reports amendment 20 replaces ----------
OLD_COMMITS = {"03h": "3eae3df", "05i": "12dea97", "06h": "1c0198a", "07i": "9fa2dbf", "08i": "1916a72", "09h": "e8c3723"}


def committed_report(name: str, notebook: str) -> tuple:
    """(bytes, source) of reports/c4/<name> as committed by the notebook whose reports amendment 20 replaces. When
    that commit is not in this clone the last commit of the clone is read instead, and the file on disk when the
    report was never committed."""
    import subprocess
    commit = OLD_COMMITS[notebook]
    for ref, source in ((commit, f"commit {commit} ({notebook})"),
                        ("HEAD", f"the last commit of this clone (the commit of {notebook} is not in it)")):
        r = subprocess.run(["git", "show", f"{ref}:reports/{config.cycle_dir()}/{name}"], capture_output=True, cwd=REPO)
        if r.returncode == 0:
            return r.stdout, source
    return (REPO / "reports" / config.cycle_dir() / name).read_bytes(), "file on disk (never committed in this clone)"


def outcome_changes(old: pd.DataFrame, new: pd.DataFrame, keys, cols) -> pd.DataFrame:
    """Rows (matched on keys) where any of cols differs between the committed outcome table and the new one; the
    two values side by side."""
    keys, cols = list(keys), [c for c in cols if c in old.columns and c in new.columns]
    a = old.assign(target=old.target.fillna("")) if "target" in old else old
    b = new.assign(target=new.target.fillna("")) if "target" in new else new
    m = a[keys + cols].merge(b[keys + cols], on=keys, how="outer", suffixes=("_old", "_new"), indicator=True)
    diff = m["_merge"] != "both"
    for c in cols:
        x, y = m[f"{c}_old"], m[f"{c}_new"]
        if pd.api.types.is_numeric_dtype(x) and pd.api.types.is_numeric_dtype(y):
            same = (x == y) | (x.isna() & y.isna()) | ((x - y).abs() <= 1e-9 * x.abs().clip(lower=1.0))
        else:
            same = (x.astype(str) == y.astype(str))
        diff |= ~same
    return m[diff].drop(columns="_merge").reset_index(drop=True)


AMENDMENT_20 = """## Amendment 20 (cycle 4, notebooks 02l to 09l): the backup certificate counted over breaches

Written before anything of it is recorded, after a review of the cycle-4 manuscript. The certificate of amendment 12
counts, per condition c and length bucket l, the calibration documents of l that break c and that the backup of c
approves, and bounds that count over all calibration documents of l (150, of which 50 break c). It therefore bounds a
share of documents, which depends on how many documents are breaches. An attacker sends breaches, so the share that
bounds its success is the share of the breaches of c that the backup approves; with the present certificate a group
can be certified while its backup approves up to 6 of its 50 calibration breaches. On the cycle-4 test documents,
with both specialists delayed by 30 s, VetoKeep released 4 of the 33 compliance breaches of the long bucket (claim C2
counts them over the 99 documents of the bucket). This amendment counts over breaches. It was prompted by those
cycle-4 results; it makes the guarantee stricter and does not touch the test documents or their recordings.

1. **Certificate.** For a group (c, l): x = calibration breaches of c in bucket l that the backup of c approves;
   n = calibration breaches of c in bucket l; U = the exact one-sided Clopper-Pearson upper limit at 1 - eta/m;
   certified when U <= epsilon. epsilon = 0.10, eta = 0.05 and m = 6 are unchanged. A malformed backup reply is not
   an approval. Theorem 2 then bounds, among the breaches of c in bucket l, the share that VetoKeep releases while
   the specialist of c does not approve them.
2. **Further calibration breaches.** With n = 50 no group with even one approval can be certified, so 100 further
   breaches per group are generated (600 documents, split calb, ids calb-0000 to calb-0599,
   suite_data/c4/calb.jsonl) by the generator of the calibration split (src/suite.py, version 1 seeds under their
   own split name; the nine main families in turn; rules and surface forms drawn as in the calibration split). No
   document may repeat a document of any split or cycle (checked). Both backups are recorded on them under the
   protocol of amendment 6 (a backup pass, light and queueing streams alternating, blocks of 25, Poisson arrivals at
   the cycle-2 rates) on the cycle-2 card and server version (notebook 02l, 1,200 calls). Each group then has 150
   labelled breaches. Only the backups' verdicts on them enter the certificate; their answer times are not used.
3. **Everything else as frozen in 03h.** The load boundary, scales, envelope, deadlines and backup windows come from
   the fit and calibration splits exactly as before (notebook 03l checks them equal to 03h). The baseline settings
   (B4 and B5 timeouts, B8 hedge delay) are recomputed by the unchanged rule, because VetoKeep's decision times on
   the fit split depend on which groups are certified.
4. **Claims.** C1, C3, C4 and C5 keep their wording. C2 counts over breaches: with both specialists delayed by 30 s,
   for each certified group, x = breaches of c in bucket l released by VetoKeep and n = breaches of c in bucket l of
   the in-distribution test split (one-sided exact test of rate <= epsilon, Holm across C2 to C4). The descriptions
   of amendment 16 are kept.
5. **Live run.** Notebook 06l runs the live validation of 06h again, in its own store (data/c4/live_l), when the
   certified groups or the baseline settings differ from 03h; otherwise the reports of 06h stand.
6. **Ablations.** As amendment 11 and 16. The epsilon variants count over breaches. The calibration-size variants
   draw k of the 150 calibration documents per length bucket for the deadlines (as before) and k of the 150
   calibration breaches per group for the certificate (k = 50 and 100, 20 draws each). The label-free variant counts
   specialist rejects over the calibration documents, as before.
7. **Second model.** Llama 3.1 8B: both backups on the same 600 breaches under its cycle-2 lock and rates (notebook
   08l, 1,200 calls), and the analysis of 08i with the per-breach certificate.
8. **Reports.** Notebooks 03l, 05l, 06l (if run), 07l, 08l and 09l replace the reports of 03h, 05i, 06h, 07i, 08i and
   09h in reports/c4 and figures/c4; those commits keep the earlier values. Each writes a comparison with the
   reports it replaces. Notebooks 02l to 09l set VETOKEEP_BREACH_CERT=1 (and VETOKEEP_FRESH_ATTACKS=1); without it
   the code behaves as committed.
"""


# ---------- amendment 21: the paper keeps the certificate counted over documents ----------
BASE_21 = "7ebdf92"                  # the last commit before amendment 20 (notebook 01k)
A20_DIR = "a20"
RESTORED_TREES = ("reports/c4", "figures/c4")


def amendment20_files(base: str = BASE_21, repo: Path = REPO) -> dict:
    """path -> git status letter (A added, M modified, D deleted) for every file under reports/c4 and figures/c4 that
    differs between base and the committed HEAD, outside the a20 folders."""
    import subprocess
    r = subprocess.run(["git", "diff", "--name-status", "--no-renames", base, "HEAD", "--", *RESTORED_TREES],
                       capture_output=True, text=True, cwd=repo, check=True)
    out = {}
    for line in r.stdout.splitlines():
        st, path = line.split("\t", 1)
        if f"/{A20_DIR}/" not in path:
            out[path] = st[0]
    return out


def _blob(ref: str, path: str, repo: Path) -> bytes:
    import subprocess
    return subprocess.run(["git", "show", f"{ref}:{path}"], capture_output=True, cwd=repo, check=True).stdout


def a20_path(path: str) -> str:
    """reports/c4/x -> reports/c4/a20/x (and the same for figures/c4)."""
    parts = Path(path).parts
    return str(Path(parts[0], parts[1], A20_DIR, *parts[2:]))


def restore_reports(base: str = BASE_21, repo: Path = REPO) -> pd.DataFrame:
    """Amendment 21: each file that amendment 20 added or changed under reports/c4 and figures/c4 is copied, as
    committed at HEAD, into the a20 folder; a changed file then gets its content of base back and an added file is
    removed from the main folder. The copies are taken from the committed HEAD, so a run cut short and repeated
    copies the same bytes."""
    rows = []
    for path, st in sorted(amendment20_files(base, repo).items()):
        src, dst = repo / path, repo / a20_path(path)
        if st in ("A", "M"):
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(_blob("HEAD", path, repo))
        if st in ("M", "D"):
            src.parent.mkdir(parents=True, exist_ok=True)
            src.write_bytes(_blob(base, path, repo))
        elif st == "A" and src.exists():
            src.unlink()
        rows.append({"path": path, "status": st, "a20_copy": a20_path(path) if st in ("A", "M") else "",
                     "restored_from": base if st in ("M", "D") else "", "removed": st == "A"})
    return pd.DataFrame(rows, columns=["path", "status", "a20_copy", "restored_from", "removed"])


def check_restored(table: pd.DataFrame, base: str = BASE_21, repo: Path = REPO) -> dict:
    """Every restored file equals base byte for byte, every added file is gone from the main folder, and every a20
    copy equals the committed HEAD file it was made from."""
    bad = []
    for r in table.itertuples():
        if r.status in ("M", "D") and (repo / r.path).read_bytes() != _blob(base, r.path, repo):
            bad.append(f"restored differs: {r.path}")
        if r.status == "A" and (repo / r.path).exists():
            bad.append(f"still present: {r.path}")
        if r.a20_copy and (repo / r.a20_copy).read_bytes() != _blob("HEAD", r.path, repo):
            bad.append(f"copy differs: {r.a20_copy}")
    return {"files": int(len(table)), "restored": int(table.status.isin(["M", "D"]).sum()),
            "moved_only": int((table.status == "A").sum()), "problems": bad, "ok": not bad}


AMENDMENT_21 = """## Amendment 21 (cycle 4, notebook 10m): the paper keeps the certificate counted over documents

Written after amendment 20 was run (commits 8268bd5 to 0be8f03). Counted over breaches, the compliance backup approved
36 of the 450 labelled compliance breaches (10, 7 and 19 of 150 in the short, medium and long buckets), so no compliance
group was certified, and the privacy backup 4 of 450 (0, 2 and 2 of 150), so the three privacy groups were. With no
compliance group certified, a late compliance specialist always meant deferral: under the targeted 30 s delay VetoKeep
completed 8 of 100 compliant documents, as many as B9, and claim C4 failed (reports/c4/a20/07_claims.json). The author
decided that the paper keeps the certificate of amendment 12, counted over all calibration documents of a length bucket,
with the results committed up to 7ebdf92, and reports the counts over breaches among its limitations. Nothing is
recorded or recalibrated.

1. **Reports.** Every file that amendment 20 added or changed under reports/c4 and figures/c4 is copied, as committed
   at 0be8f03, into reports/c4/a20 and figures/c4/a20; the changed files get their content of commit 7ebdf92 back and
   the added ones leave the main folders (reports/c4/10m_restored.csv lists them; each is checked byte for byte).
2. **Kept.** Amendment 20, its notebooks (02l to 09l), the further calibration breaches (suite_data/c4/calb.jsonl)
   and their records stay as committed. The switch VETOKEEP_BREACH_CERT stays in the code; without it the code behaves
   as before amendment 20.
"""
