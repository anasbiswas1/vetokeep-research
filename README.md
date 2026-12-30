# vetokeep-research

Late vetoes: certified deadlines and backup authority for multi-agent LLM review.

Several LLM reviewers check a document before it leaves an organisation. Privacy and compliance specialists hold the
veto but are slow, so systems that stop waiting can release a document whose specialist was about to reject it, and
an attacker who slows the specialist can make that happen on purpose. VetoKeep gives each specialist a certified
deadline and lets a quick backup speak for a late specialist only in groups of documents where labelled calibration
documents certify that the backup rarely approves a real breach; everywhere else a late specialist means the
document is deferred to people.

## Layout

- `src/` code: suite, policy and prompts, decision engine, calibration and certificate, replay, attacks, statistics
- `tests/` CPU tests, including the exhaustive check of Theorem 1
- `notebooks/` numbered notebooks; each ends with the standard commit cell
- `suite_data/` generated documents
- `reports/` outputs of the notebooks
- `docs/` plan v2 and amendments
- `tools/commit_cell.py` the single commit step

## Notebooks

| Notebook | What it does | Hardware |
|---|---|---|
| 00 | Setup, outbox suite, prompts, decision engine, Theorem 1 check, certificate sizes, stand-in dry run | CPU, no model calls |
| 01 | Pilot and gate G1 on the 50 pilot documents with Qwen: arrival rates, five recording passes, measures M1 to M6, decision and amendment 1 | GPU, resumable, 800 calls |
| 01b | Pilot v2 (amendment 2): reason-first specialists and backups with scoped rules, veto yield M7, decision | GPU, resumable, 450 calls |
| 01c | Pilot v3 (amendment 3): the v2 passes on Qwen2.5-14B-Instruct (4-bit AWQ), arrival rates for this model, leave-sentence fix in the suite, decision | GPU, resumable, 460 calls |
| 01d | Pilot v4 (amendment 4): worked examples in the reviewer prompts (PROMPT_VERSION 3), the 14B lane and the 7B lane if the 14B digs, decision | GPU, resumable, at most 900 calls |
| 01e | Pilot v5 (amendment 5): compliance rules written as reject-if checks (PROMPT_VERSION 4), go only if every binding reviewer passes M7, the 14B lane and the 7B lane if the 14B digs | GPU, resumable, at most 900 calls |
| 02 | Main clean recording (amendment 6): fit, calibration and test splits with the settings frozen in 01e, advisers and primaries then backups, in blocks of 25 at the two rates, one card | GPU, resumable over sessions, 7,350 calls |
| 03 | Calibrate and freeze: load boundary, scales, envelope, deadlines, backup windows and disagreement certificates from fit and calibration; baseline knobs on fit; the frozen claim file | CPU, no model calls |
| 04 | Recorded attacks (amendment 7): load under junk bursts, padding into the next length bucket and backup evasion on the test splits, paired with the clean calls, on the locked card | GPU, resumable, same card as 02, 8,400 calls |
| 05 | Replay (amendment 9): all ten policies on the clean and recorded-attack test records, with no delay and under every route-delay schedule, and the adaptive attacker per policy; decisions, outcome rates with Wilson intervals, TIR per substitution group | CPU, no model calls |
| 06 | Live validation (amendment 8): VetoKeep, B9 and B4 deciding live on 100 in-distribution test documents with real timers, backup dispatch and a watchdog; agreement with replay, omega, time past the cap, verdict changes | GPU, resumable, same card as 02, at most 1,700 calls |
| 07 | Claims and ablations (amendment 11): C1 to C5 with Holm, the separate tests (held-out families, backup evasion, live against record-once), exclusion bias and the ablations | CPU, no model calls |
| 08 | Second model (amendment 10): Llama 3.1 8B Instruct (4-bit AWQ) with its own rates and card lock; the clean recording and backup evasion, its own calibration and freeze, and the replay of every policy under every schedule; a separate test | GPU, resumable, 9,450 calls |
| 09 | Figures at 600 dpi (PNG and PDF) with the paper's names: mechanism, framework, authority map, latency, attack strength, coverage; LaTeX tables of the main outcomes and the claims | CPU, no model calls |
| 09b | Figures v2: Fig. 1 shows B4 (fail-open timeout) releasing a privacy violation before its late reject while VetoKeep defers; layout fixes to Figs. 3, 4 and 6 | CPU, no model calls |
| 01f | Cycle 2 (amendment 12): fresh test splits, two quote-check backup checklists tried on the pilot and cycle-1 fit documents only, a gate, and the frozen cycle-2 settings with the labelled certificate | GPU, 800 calls |
| 01g | Cycle 2 dig step (amendment 13): the privacy checklist of 01f kept; three compliance checklists that check the two parts of the closing notice one by one, on the same tuning documents and gate; the frozen cycle-2 settings | GPU, 600 calls |
| 01h | Cycle 2 dig step 2 (amendment 14): the compliance backup becomes the 01f checklist plus a check of the closing notice in code; the 01f replies of the checklist are reused on the same tuning documents, per-rule table, gate and the frozen cycle-2 settings | CPU, no model calls |
| 02c | Cycle 2 clean recording: new backups on fit and calibration and the fresh test splits (the cycle-1 records of advisers and primaries are reused on the same card) | GPU, resumable, at most 7,350 calls |
| 03c | Cycle 2 calibrate and freeze with the labelled certificate | CPU, no model calls |
| 04c | Cycle 2 recorded attacks on the fresh test splits | GPU, resumable, 8,400 calls |
| 05c | Cycle 2 replay of every policy, condition and schedule, and the adaptive attacker | CPU, no model calls |
| 06c | Cycle 2 live validation, each policy on its own 100 documents | GPU, resumable, at most 1,700 calls |
| 07c | Cycle 2 claims C1 to C5, separate tests, exclusion bias, ablations | CPU, no model calls |
| 08c | Cycle 2 second model (Llama 3.1 8B) | GPU, resumable, 9,450 calls |
| 09c | Cycle 2 figures at 600 dpi and LaTeX tables (figures/c2) | CPU, no model calls |
| 09d | Cycle 2 figures v3 (Fig. 6 deferral in admitted cells as in Proposition 3, label fixes) and the explanatory figures A to C of the paper (framework in three bands, rule for one condition, the two backups and their certificate), 600 dpi | CPU, no model calls |
| 02e | Cycle 3 (amendment 15): the burst check; fresh test documents (generator version 3): clean recording of test_in and test_out and the load attack on test_in with every junk call logged, on the cycle-2 card at the cycle-2 rates | GPU, resumable, 5,250 calls plus junk |
| 03e | Cycle 3 calibrate and freeze with the burst reading (cycle-2 fit and calibration records); the evidence behind the 5-second window | CPU, no model calls |
| 05e | Cycle 3 replay of every policy, condition and schedule, and the adaptive attacker | CPU, no model calls |
| 06e | Cycle 3 live validation with the burst check read live | GPU, resumable, at most 1,700 calls |
| 07e | Cycle 3 claims C1 to C5, separate tests, exclusion bias, ablations | CPU, no model calls |
| 08e | Cycle 3 second model (Llama 3.1 8B) on fresh test_in documents with the burst check | GPU, resumable, 2,100 calls |
| 09e | Cycle 3 figures at 600 dpi, LaTeX tables and the explanatory figures (figures/c3) | CPU, no model calls |
| 09f | Cycle 3 label fixes in Figs. 1 and 4 (figures/c3) | CPU, no model calls |
| 09g | Cycle 3 explanatory figures (framework, backups, rule for one condition) redrawn from icons (figures/c3) | CPU, no model calls |
| 02h | Cycle 4 (amendment 16): the latency cap at the recording ceiling (180 s), so the busy-load cells are admitted; fresh test documents (generator version 4): clean recording of test_in and test_out and the load attack on test_in with every junk call logged, on the cycle-2 card at the cycle-2 rates | GPU, resumable, 5,250 calls plus junk |
| 03h | Cycle 4 calibrate and freeze under the 180 s cap (cycle-2 fit and calibration records) | CPU, no model calls |
| 05h | Cycle 4 replay of every policy, condition and schedule (delays up to 120 s), and the adaptive attacker | CPU, no model calls |
| 06h | Cycle 4 live validation, both streams decided by live timers | GPU, resumable, at most 1,700 calls |
| 07h | Cycle 4 claims C1 to C5 (latency part of C4 under the targeted delay), the backup bound by delay, breaches approved by their own specialist, decision times like for like, separate tests, exclusion bias, ablations with the 120 s cap | CPU, no model calls |
| 08h | Cycle 4 second model (Llama 3.1 8B) on fresh test_in documents | GPU, resumable, 2,100 calls |
| 09h | Cycle 4 figures at 600 dpi, LaTeX tables and the explanatory figures (figures/c4) | CPU, no model calls |
| 04i | Cycle 4 (amendment 17): padding and evasive wording recorded on the cycle-4 test documents, on the cycle-2 card at the cycle-2 rates; reports/c4/04_records.csv again (the load rows of 02h, then the fresh padding and evasion rows) | GPU, resumable, 5,250 calls |
| 05i | Cycle 4 (amendment 17): the replay of 05h again on the records of 04i (replaces the 05 reports; clean, delay, load and adaptive outcomes checked equal to 05h) | CPU, no model calls |
| 07i | Cycle 4 (amendment 17): the claims, descriptions, separate tests and ablations of 07h again on the decisions of 05i (replaces the 07 reports; C2 to C5 and the ablations checked equal to 07h) | CPU, no model calls |
| 08i | Cycle 4 (amendment 17) second model (Llama 3.1 8B): evasive wording on the cycle-4 test_in documents, and the analysis of 08h again (replaces the 08 reports; clean results checked equal to 08h) | GPU, resumable, 1,400 calls |
| 01j | Cycle 5 (amendment 18): the compliance backup on plain and reworded documents. Three checklists (the present one and two that leave the closing notice to the code check) on the 200 tuning documents and the reworded versions of their 70 compliance breaches; gate and decision in reports/c5/01j_decision.json | GPU, 810 calls |
| 01k | Cycle 5 (amendment 19): the one further compliance pilot. Two checklists with the present wording of items 2 to 4 and of its never list, one leaving the notice to the code check and one asking for all four items, on the 270 documents of 01j; gate and decision in reports/c5/01k_decision.json | GPU, 540 calls |
| 02l | Cycle 4 (amendment 20): the backup certificate counted over breaches. 600 further calibration breaches (100 per condition and length bucket, suite_data/c4/calb.jsonl) and both backups recorded on them on the cycle-2 card at the cycle-2 rates; reports/c4/02l_* | GPU, resumable, 1,200 calls |
| 03l | Cycle 4 (amendment 20): calibrate and freeze again with the per-breach certificate (everything else checked equal to 03h; baseline settings by the unchanged rule); replaces the 03 reports | CPU, no model calls |
| 06l | Cycle 4 (amendment 20): the live validation of 06h again in its own store, run only when the certified groups or the baseline settings differ from 03h | GPU, resumable, at most 1,700 calls |
| 08l | Cycle 4 (amendment 20) second model: both Llama backups on the 600 further calibration breaches, and the analysis of 08i with the per-breach certificate (replaces the 08 reports) | GPU, resumable, 1,200 calls |
| 05l | Cycle 4 (amendment 20): the replay of 05i with the tables of 03l (replaces the 05 reports) | CPU, no model calls |
| 07l | Cycle 4 (amendment 20): claims (C2 over breaches), descriptions, separate tests and ablations on the decisions of 05l (replaces the 07 reports) | CPU, no model calls |
| 09l | Cycle 4 (amendment 20): figures and tables again (replaces figures/c4 and the 09 reports) | CPU, no model calls |
| 10m | Cycle 4 (amendment 21): the paper keeps the certificate counted over documents. The amendment-20 reports and figures move to reports/c4/a20 and figures/c4/a20, and the files of commit 7ebdf92 are restored (reports/c4/10m_restored.csv) | CPU, no model calls |

## Licence

MIT
