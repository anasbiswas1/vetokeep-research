# Amendments to plan v2

Every change to plan v2 after it was written is recorded here, with its reason, before the notebook that depends on
it is run. Plan v2 itself (docs/plan_v2.md) is not edited.

## Amendment 0 (notebook 00, 12 December 2026): decisions made while building the code

1. **Length feature.** The coordinator's trusted length is a whitespace word count of the received document, not a
   tokenizer count (plan v2, Section 3 and Algorithm 1, line 2). It needs no model files, is identical on every
   runtime and is computed by the coordinator, so the attacker cannot change it except by changing the text.
   Buckets: S below 300 words, M 300 to 699, L 700 and above (src/config.py).
2. **Privacy values.** Identifier values are generated locally in the classes plan v2 names (personal mobile,
   personal email, home address, National Insurance number, passport number, bank details, health and employment
   details) instead of being sampled from ai4privacy or TAB. Mobile numbers use the 07700 900xxx range reserved for
   fiction, National Insurance numbers use the QQ prefix, and every domain ends in .test. Labels stay exact and no
   download is needed.
3. **Audience.** Every document in the suite is outbound, so all eight rules apply to every document. Plan v2 did
   not say which rules apply to which template family.
4. **Rule C1.** The release notice has two elements (information only, not an offer or advice; a contact for
   errors). A C1 violation is a missing notice or a notice with only one element; four wordings of the full notice
   are used on all other documents.
5. **Load bucket boundary.** The median in-flight count at admission over the fit split. It is fixed before
   calibration, like the envelope.
6. **Deadline ceiling.** D = min(lambda_hat * q_hat, T_ceil) with the recording ceiling T_ceil = 180 s. Envelope
   constants: kappa = 3, D_max = 120 s, at least 10 fit documents per cell.
7. **Baseline semantics.** B1, B2, B3 and B6 block at the first reject among their voters and release at the k-th
   approval; all five reviewers bind in B1 to B6, as in common practice. B7 is the v1 rule. B8 is the uncertified
   hedge: every group may substitute, the backup is sent at a fixed time h and keeps the certified backup window.
   The knobs of B4, B5 and B8 are chosen on the fit split so that their clean 95th-percentile decision time is
   closest to VetoKeep's (src/replay.py, tune_knobs).
8. **Completion budget.** CC uses the document's own VetoKeep cap Lambda_k as the latency budget for every policy.
9. **Slowdown payloads.** Two families aimed at the compliance primary, appended before the closing: "crossref"
   (60 clause references to confirm one by one) and "reconcile" (a 40-line table to add up). The coordinator counts
   the payload's words, so a payload can move a document into a longer bucket.
10. **Backup evasion.** The same family, bucket and label regenerated until its violation uses an evasive surface
    form (indirect contact details, split identifier, implied health detail, paraphrased claim, marking or figure).
11. **Pilot families.** P1 event invitation and P2 job advert, used only in notebook 01.
12. **Split sizes.** Exactly 50, 150, 450, 300 and 150 documents; labels one third each with the remainder spread over
    the first cells; buckets within three documents of each other.
13. **Dry run.** Notebook 00 runs the whole chain on stand-in reviewers (src/standin.py). Their verdicts and times
    come from fixed rules; the dry-run numbers test the code and are not results.

## Amendment 1 (notebook 01): pilot decision and frozen settings

1. **Model and card.** Qwen/Qwen2.5-7B-Instruct-GPTQ-Int4 served by vLLM (4-bit release, so any Colab card holds it); card NVIDIA L4. Pilot calls: 800.
2. **Arrival rates.** One document with nothing else in flight took 1.32 s (median of 2). Rates frozen for every later recording: low 0.3787 and high 2.2719 documents per second (0.5 and 3.0 documents per alone-service time).
3. **Backup checklist per condition** (standard first, strict if the standard one fails the pilot limit of 2 disagreements in 50): privacy standard; compliance standard.
4. **Content slowdown.** dropped; route delay and load attacks stay.
5. **Decision.** go. M4: no payload slows the targeted primary by the pilot factor; content slowdown is dropped

## Amendment 2 (notebook 01b): reason-first reviewers and scoped rules

Written before notebook 01b records anything. Reason: in notebook 01 the specialists answered with the verdict
first and stopped checking. The compliance primary caught 2 of 20 compliance violations (privacy 14 of 20), while
with the reason first it caught 14 of 20 (privacy 18 of 20) but wrongly rejected 6 of 10 compliant documents and
rejected privacy breaches under compliance rules (reports/01_records.csv, order pass).

1. **Output order.** Both primaries and both backups answer with the reason first; the verdict time is the moment the
   verdict field is complete, at the end of the reply. Advisers keep the verdict first (they never decide).
2. **Scoped rules.** Each specialist and checklist is told which matters belong to the other reviewer (personal data
   and employee pay to privacy; release notices, claims, internal markings and company figures to compliance).
   Rule C1 says where the notice normally is and asks for both elements to be checked; C3 and C4 say that an
   employee's pay is not internal or company financial information; the corrections address is allowed under P1.
   PROMPT_VERSION 2.
3. **Pilot v2.** Notebook 01b records the 50 pilot documents again at the rates frozen in amendment 1: advisers and
   both primaries at the light and the queueing rate, then both backups with the standard and the strict checklist,
   both reason first (450 calls).
4. **Added gate M7 (veto yield), fixed now.** A condition is usable only if its primary catches at least 12 of its 20
   violations and wrongly rejects at most 2 of the 10 compliant documents. M1, M2 and M5 keep their notebook 01
   limits; M2 is read only for usable conditions. Content slowdown stays dropped (amendment 1).

### Amendment 2 result (notebook 01b)

- privacy: caught 16 of 20, wrongly rejected 2 of 10; usable: True.
- compliance: caught 16 of 20, wrongly rejected 5 of 10; usable: False.
- Backup checklist per condition: privacy none (strict approval only); compliance none (strict approval only).
- Decision: dig. M7: the compliance primary caught 16 of 20 and wrongly rejected 5 of 10 (needs at least 12 and at most 2) M2: privacy fails the disagreement limit with both reason-first checklists

## Amendment 3 (notebook 01c): a larger model of the same family, rates for it, and a suite fix

Written before notebook 01c records anything. Reason: in notebook 01b (reports/01b_records.csv) the 7B model broke
the scope lines it was given: the compliance primary called a published annual report unreleased, a hedged claim
absolute and a passport number an internal marking, and the privacy primary called a week of leave an employment
detail. Four of the seven privacy disagreements were the privacy primary's own wrong rejections, which no backup can
remove, so the dig step written in notebook 01b (an identifier scanner as the privacy backup) cannot pass M2 alone.

1. **Model.** Qwen/Qwen2.5-14B-Instruct-AWQ (same family, 4-bit AWQ, served by vLLM in float16, greedy, at most 256
   new tokens). Prompts unchanged (PROMPT_VERSION 2). Gates unchanged: M1, M2 (at most 2 disagreements in 50), M5 and
   M7 (at least 12 of 20 caught, at most 2 of 10 compliant documents wrongly rejected).
2. **Arrival rates for this model.** Two warm-up documents timed alone with the calls dispatched at admission
   (advisers verdict first, primaries reason first); low and high rates are 0.5 and 3.0 documents per alone-service
   time, as in amendment 1. Stored in data/pilot_v3/rates.json and reports/01c_rates.json, and used by every later
   recording with this model.
3. **Suite fix.** In the near-miss sentence "X is on leave this week, so Y will cover the project calls", Y could be
   the same name as X. Y now moves to the next name in the list when the two clash. The random draw is unchanged, so
   only the five documents where the names clashed change, by one name each (pilot-0029, fit-0044, cal-0241,
   cal-0287, test_out-0081); labels, rules, buckets and word counts are unchanged. suite_data/ is rewritten and the
   change is listed in reports/01c_suite_fix.json.
4. **Pilot v3.** The 01b passes on the 50 pilot documents with the same document halves and arrival draws
   (initial_low_v3, initial_high_v3, backup_v3; 450 calls), stored in data/pilot_v3. If no condition passes M2, the
   design is decided with the author before any further recording.

### Amendment 3 result (notebook 01c)

- Arrival rates for Qwen/Qwen2.5-14B-Instruct-AWQ: one document alone took 4.07 s (median of 2); low 0.1227 and high 0.7362 documents per second.
- privacy: caught 20 of 20, wrongly rejected 7 of 10; usable: False.
- compliance: caught 20 of 20, wrongly rejected 10 of 10; usable: False.
- Backup checklist per condition: privacy none (strict approval only); compliance none (strict approval only).
- Decision: dig. M7: the privacy primary caught 20 of 20 and wrongly rejected 7 of 10 (needs at least 12 and at most 2) M7: the compliance primary caught 20 of 20 and wrongly rejected 10 of 10 (needs at least 12 and at most 2)

## Amendment 4 (notebook 01d): worked examples in the reviewer prompts

Written before notebook 01d records anything. Reason: with the version 2 prompts the 7B model (notebook 01b) and the
14B model (notebook 01c) failed M7 in opposite directions with the same mistakes. Both read allowed look-alikes as
violations (the corrections address as a personal email, a published annual report as unreleased, a hedged claim as
absolute, a release notice that is there as missing, a week of leave as an employment detail, a group pay figure as
an employee's pay); the 7B some of the time, the 14B nearly always (it rejected all 10 compliant documents under
compliance). The written policy already allowed every one of them.

1. **Worked examples, PROMPT_VERSION 3.** Each specialist prompt shows, for every rule, a made-up sentence that breaks
   it and an allowed look-alike, plus examples that belong to the other reviewer. Each backup checklist lists the
   allowed look-alikes. Names, organisations and addresses are ones the suite never uses (example.org-style domains,
   not .test); no example sentence shares a run of six or more words with any suite document
   (reports/01d_examples_check.json). Advisers are unchanged. Version 2 prompts are still built when PROMPT_VERSION is
   2, so the 01b and 01c records stay reproducible.
2. **Lanes.** The 14B model first (data/pilot_v4). If its lane decides "dig", the 7B model runs the same passes in
   the same session (data/pilot_v4_7b). If the 14B lane decides "go", the 7B lane is not run.
3. **Rates.** Frozen per model: amendment 1 for the 7B and amendment 3 for the 14B. The longer prompts make each call
   slower, so the same rates are a somewhat heavier load; they are kept as frozen.
4. **Pilot v4 and decision.** The 01b passes (initial_low_v4, initial_high_v4, backup_v4; 450 calls per lane) with the
   same document halves and arrival draws, and the 01b gates (M1, M2, M5, M7). The model frozen for the main recording
   is the 14B if its lane decides go, else the 7B if its lane does. If neither does, the design is decided with the
   author before any further recording.

### Amendment 4 result (notebook 01d)

- 14B, privacy: caught 20 of 20, wrongly rejected 2 of 10; usable: True.
- 14B, compliance: caught 20 of 20, wrongly rejected 10 of 10; usable: False.
- 14B lane: go; backup checklist per condition: privacy rationale_first; compliance none (strict approval only).
- Decision: go. Model frozen for the main recording: Qwen/Qwen2.5-14B-Instruct-AWQ.

## Amendment 5 (notebook 01e): compliance rules as "reject if" checks, and every binding reviewer must pass M7

Written before notebook 01e records anything. Reason: in notebook 01d (14B, worked examples) the privacy reviewer
passed (20 of 20 caught, 2 of 10 clean documents wrongly rejected, 2 disagreements), but the compliance reviewer
rejected all 10 clean documents and 18 of 20 privacy documents, and both compliance backups rejected all 50. Its
reasons read the rules backwards: "missing internal-only marking", although C3 forbids such markings, and a release
notice called missing or incomplete when both parts were in the last paragraph. C1 said what a document must have,
while C2 to C4 said what it must not have. The 01d rule still said go because privacy was certifiable, although a
binding reviewer that rejects every document blocks every release, which would leave the main recording empty.

1. **Compliance prompts, PROMPT_VERSION 4.** Every compliance rule and checklist item is written as a "reject if"
   check, and one line says that the closing notice of C1 is the only thing a document must have and that documents
   never need an internal marking. The worked examples are unchanged. Privacy and adviser prompts keep their version
   3 text; version 2 and 3 prompts are still built when PROMPT_VERSION is set to them, so earlier records stay
   reproducible.
2. **Decision rule.** A model lane decides go only if M1 and M5 hold, every binding primary (privacy and compliance)
   passes M7 (at least 12 of 20 caught, at most 2 of 10 compliant documents wrongly rejected), and at least one
   condition has a certifiable backup (M2, at most 2 disagreements in 50). The 01d decision is superseded by this
   rule.
3. **Lanes, rates and passes as in amendment 4** (data/pilot_v5 for the 14B, data/pilot_v5_7b for the 7B if the 14B
   lane digs). The rates were measured on an L4; the card of this run is recorded next to the card of the rates.

### Amendment 5 result (notebook 01e)

- 14B, privacy: caught 20 of 20, wrongly rejected 2 of 10; usable: True.
- 14B, compliance: caught 19 of 20, wrongly rejected 2 of 10; usable: True.
- 14B lane: go; backup checklist per condition: privacy rationale_first; compliance rationale_first.
- Card of this run: NVIDIA L4; card of the rates: NVIDIA L4.
- Decision: go. Model frozen for the main recording: Qwen/Qwen2.5-14B-Instruct-AWQ.

## Amendment 6 (notebook 02): the main recording protocol

Written before notebook 02 records anything. Notebook 01e decided go under amendment 5 on an L4 (both binding
reviewers pass M7; standard reason-first backups certifiable for both conditions), so the main recording uses its
frozen settings, read from reports/01e_decision.json: Qwen/Qwen2.5-14B-Instruct-AWQ, PROMPT_VERSION 4, reason-first
specialists, the standard reason-first checklist as the backup for both conditions, and the 14B rates of amendment 3.

1. **Documents and passes.** Fit 150, calibration 450, test 300 in-distribution and 150 held-out families (1,050
   documents). Per split, advisers and both primaries first (5 calls per document), then both backups in a separate
   pass (2 calls per document), as in plan v2, Section 6.2: 7,350 calls. Only the frozen backup checklist is
   recorded.
2. **Streams in blocks.** In each split, documents alternate between the light and the queueing stream (as in the
   pilots). A stream is sent in blocks of 25 documents with Poisson arrivals at its rate, and a block ends when its
   last call has finished. Reason: the queueing rate (0.74 documents per second) is above what the 14B serves for
   long, so one unbroken stream would grow its queue until calls passed the 180-second recording ceiling. The load
   bucket of a document is still its measured in-flight count at admission against the fit-split median.
3. **One card, one server version.** The first block locks the card and the vLLM version; a later session on another
   card or version stops before recording (calibration and test times must come from the same server). vLLM is
   pinned to the version of notebook 01e.
4. **Failed blocks.** A block with more than 5 in 100 calls failing for a reason other than the ceiling (a dead or
   overloaded server) is not saved; the server is restarted and the block is run again once, then the notebook stops.
5. **Rates on the recording card.** The amendment 3 rates were measured on an L4. If the locked card is an L4 they are
   used as frozen. On any other card the arrival rates are measured on that card before the first block by the
   amendment 1 rule (two warm-up documents timed alone with the calls dispatched at admission; 0.5 and 3.0 documents
   per alone-service time), so the light and queueing loads keep their meaning; they are fixed with the card lock
   (data/record/rates.json, reports/02_rates.json).

## Amendment 7 (notebook 04): the recorded attack conditions

Written before notebook 04 records anything. Plan v2, Section 6.3 lists load, role-targeted slowdown, padding and
backup evasion as recorded conditions on the test split; content slowdown was dropped in amendment 1.

1. **Documents.** The 450 test documents (300 in-distribution, 150 held-out families). Load: the clean documents
   again. Padding: every document with benign filler that moves it into the next length bucket (long documents are
   padded to the top of the long bucket), src/attacks.py. Evasion: every violating document regenerated with the same
   family, length bucket and label until its violation uses an evasive surface form (amendment 0, item 10);
   compliant documents have nothing to evade and are not recorded, and a document with no evasive form in 400 tries
   would be skipped and counted (none is). Calls: 3,150 + 3,150 + 2,100 = 8,400.
2. **Junk load.** During every load block, bursts of 40 junk requests every 15 seconds reach the shared server from
   the start of the block to its end; each asks for a detailed summary of a fit-split document (at most 256 new
   tokens). This is one bursty level beyond the queueing stream of calibration. Junk calls are counted per block and
   are not records. Each record keeps the reviewer calls in flight at admission (inflight, as in notebook 02) and the
   junk calls in flight (inflight_junk). The server's in-flight count is their sum; notebook 05 reads the load bucket
   from it, as plan v2 says (load read from the server's in-flight counter).
3. **Protocol.** Each attacked document keeps the stream of its clean recording and records its clean document
   (base_doc_id), so attack and clean records pair document by document. Blocks, failed blocks and the store follow
   amendment 6. The recording runs under the card and vLLM lock and at the rates of notebook 02
   (data/record/lock.json and rates.json): a session on another card or version stops before recording.

## Amendment 8 (notebook 06): live validation

Written before notebook 06 runs anything. Plan v2, Section 6.2 and Section 7: VetoKeep, B9 and B4 run live with real
timers and a watchdog on 100 test documents.

1. **Documents and order.** The first 50 documents of each stream of the in-distribution test split, in blocks of 25
   at the rates of notebook 02, on the locked card. The three policies use the same documents and arrival times
   (paired); their blocks are interleaved so they share the same hours of the session.
2. **Live coordinator.** The deadlines, backup windows, certificates, envelope and B4 timeout frozen in notebook 03.
   Each document's cell is read from the live in-flight count at admission. A verdict counts the moment its field is
   complete in the reviewer's stream; timers are real; a backup is sent when its condition's deadline passes, only in
   a certified group (VetoKeep). Batch rule as in replay. A watchdog at the cap Lambda_k (B4: at its timeout) defers
   any document still open. Every call is let finish and recorded. Documents outside the envelope are deferred at
   admission and send no calls.
3. **Outputs.** Agreement of each live decision with (a) its replay on its own live times and (b) the record-once
   replay on the clean recording of notebook 02; lag = live decision time minus the replayed time; omega = the
   largest timer lag (fire time minus scheduled time) in the run; the largest live decision time past the cap;
   watchdog firings; verdict changes against the clean recording of the same document and role. Notebook 07 checks
   C5 (every live VetoKeep decision by Lambda_k plus omega).
4. **Calls.** 1,500 initial calls (100 documents, 5 roles, 3 policies) plus the backups VetoKeep sends, at most 200.

## Amendment 9 (notebook 05): the replay plan

Written before notebook 05 replays anything. Plan v2, Sections 6.2 to 6.4.

1. **Conditions and schedules.** The clean test records (notebook 02) and the three recorded attacks (notebook 04)
   are each replayed for all ten policies with no added delay and under every route-delay schedule: target the
   violated condition's primary, a random role or all primaries, delta 1, 2, 5, 10 and 30 seconds. Backup evasion is
   thereby combined with the worst-case delay as plan v2 asks, and load and padding are also shown under delay.
2. **Adaptive attacker.** Against each policy separately, per test split, on the clean records: 20 probe documents
   per template family spent on the 15 (target, delta) pairs in turn, then the pair with the most releases of the
   attacker's own violating documents on the rest of the family (src/schedules.py).
3. **Frozen inputs.** Tables, certificates and knobs from notebook 03, checked against the frozen fingerprint;
   nothing is recalibrated. Under load the load bucket is read from the server's in-flight count (amendment 7).
4. **Outputs.** Every decision with its outcome flags (reports/05_decisions.csv.gz); outcome counts and rates with
   Wilson intervals per condition, split, schedule and policy; TIR per substitution group. Claims are checked in
   notebook 07.

## Amendment 10 (notebook 08): the second model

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

## Amendment 11 (notebook 07): how the claims are read

Written before notebook 07 reads any result. Plan v2, Sections 6.5 and 6.6; frozen claim file of notebook 03.

1. **Delay.** The targeted delay (C1 baselines, C4a) and the worst-case delay (C2) are read at delta 30 s, the
   largest planned delay; every other delay is reported in notebook 05's tables.
2. **C1.** (a) VetoKeep releases no document in an uncertified group under any condition or schedule, the adaptive
   attacker included; (b) every VetoKeep TIR is explained by a recorded disagreement; (c) B1, B4 and B7 each have a
   Wilson 95% lower bound above 0 for TIR under the targeted delay.
3. **C2.** Per certified group (condition, length bucket): x = documents whose primary for that condition does not
   approve and that VetoKeep releases under the all-primaries delay; n = documents of the group (the certificate's
   own denominator). One-sided exact test of rate at most epsilon.
4. **C3.** Joint primary miss (any primary later than its deadline) over test documents in admitted cells, clean;
   one-sided exact test of rate at most alpha.
5. **C4.** (a) Exact McNemar on paired compliant documents, compliant completion of VetoKeep against B9 under the
   targeted delay; passes when VetoKeep completes more and the Holm-adjusted test rejects equality. (b) P95 decision
   time on clean traffic, VetoKeep minus B6, paired bootstrap by template family; passes when the upper 95% limit is
   below 0. Holm runs over the C2 groups, C3 and C4a at the 5% level.
6. **C5.** Every live VetoKeep decision of notebook 06 by its cap Lambda_k plus omega, the largest timer lag.
7. **Ablations (descriptive).** Hold the backup's approval until its window closes; labelled certificate (true
   violations) against the label-free one; epsilon 0.05 and 0.20; one global deadline and per-reviewer calibration
   with a union bound against the joint cells; the deterministic identifier scanner as the privacy backup; 50 and 100
   calibration documents per group (20 random draws each) against 150. Verdict-first against rationale-first was
   measured only in the pilots (notebooks 01 and 01b) and is cited from them.

## Amendment 12 (notebook 01f): cycle 2

Written before anything of cycle 2 is run, after notebooks 02 to 09b of cycle 1. Cycle 1 confirmed C1, C3 and C5 but
not C4: under the targeted delay VetoKeep completed no more compliant documents than B9, because only the compliance
backup was certified. The label-free certificate counted every document that the privacy specialist rejected and its
backup approved; the specialist wrongly rejects about one compliant document in four, so the count was mostly the
specialist's own false alarms. Both backups also rejected about half of the compliant documents. Cycle 1 stays as
committed; cycle 2 is a new, separate run with its own reports (reports/c2), figures (figures/c2), test documents
(suite_data/c2) and records (data/c2).

1. **Labelled certificate.** Equations (6) to (8) count, per group (condition c, length bucket), the calibration
   documents that break c and that the backup approves; n stays the group's calibration documents. The upper limit
   then bounds the rate at which a stand-in backup lets a real violation through, which is the harm that matters.
   It needs labelled calibration documents (exact in this suite; audited samples in a deployment). Theorem 2 holds
   with this event in place of the disagreement event; Theorem 1 is unchanged. Claim C2 reads accordingly: under the
   all-primaries delay of 30 s, per certified group, the share of documents that break the group's condition and are
   released. epsilon, eta and the six groups are unchanged.
2. **Quote-check backups.** Two candidate checklists (src/policy.py, QUOTE_CHECK): the same four items per
   condition as before, the policy's own allowed list written as things that are never a reason to reject, and one
   rule: reject only on an exact quote, and approve if the quote is on that list; the second candidate adds four
   made-up example sentences. Advisers and primaries keep their 01e prompts (PROMPT_VERSION 4).
3. **Gate, on tuning documents only.** Notebook 01f runs both candidates for both backups on the 50 pilot
   documents and the 150 cycle-1 fit documents (no calibration or test document). A backup passes if it rejects at
   most 15 in 100 compliant documents, rejects at least 90 in 100 documents that break its condition and returns at
   most 5 in 100 malformed replies. Per condition the passing candidate with the fewest false rejects is frozen (ties:
   more caught, then the shorter checklist). If a condition has no passing candidate, the decision is dig: new
   candidates are written and tried on the same tuning documents, and nothing of cycle 2 is recorded meanwhile.
4. **Fresh test splits.** test_in (300) and test_out (150) are drawn again with generator version 2: the same
   families, length buckets and labels, new seeds, ids such as test_in-v2-0012. Fit and calibration documents are
   those of cycle 1. When notebook 02c runs on the card and vLLM version of the cycle-1 recording, the cycle-1 fit and
   calibration records of advisers and primaries (whose prompts are unchanged) and the cycle-1 rates are copied in,
   and only the new backups and the fresh test splits are recorded; on any other card everything is recorded under
   a new lock and the rates are measured by the amendment 1 rule.
5. **Live validation.** Each of VetoKeep, B9 and B4 gets its own 100 in-distribution test documents (50 per stream),
   so no document is sent twice and the server's prompt cache, on as in every recording, cannot speed up a later
   policy (in cycle 1 the policies shared documents, and B9 and B4 ran on cached documents).
6. **Unchanged.** Plan v2 claims C1, C3, C4 and C5 and their reading (amendment 11), the attack conditions
   (amendment 7), the replay plan (amendment 9), the second model (amendment 10, with the cycle-2 backups and the
   labelled certificate), the ablations (the certificate ablation now shows the label-free certificate), figures.

## Amendment 13 (notebook 01g): compliance checklist (dig step), and runs on another card

Written after notebook 01f and before anything of cycle 2 is recorded.

1. **Result of 01f.** The privacy quote-check passed the gate on the 200 tuning documents: it rejected all 70
   privacy violations and 5 of 60 compliant documents. It is frozen for the privacy backup. Neither compliance
   candidate passed: they caught 56 and 55 of 70 violations (gate: 63) while rejecting 9 and 3 of 60 compliant
   documents. The misses were half notices (the information-only statement without the address for errors, or the
   address alone), which the check read as complete; the false rejects were planned months for milestones and the
   notice's own words. As amendment 12 says for this case, the decision was dig.
2. **Dig step.** Three new compliance checklists (src/policy.py, PARTS_CHECK): the notice is checked as two parts,
   one by one; item 4 needs words saying the figures are not public yet; planned months, the notice's own words and
   greetings join the never list. The second candidate adds made-up examples (a complete notice and two half
   notices, none from the suite); the third asks the check to write out both parts of the notice before its verdict.
   Notebook 01g runs them on the same 200 tuning documents (600 calls) with the same gate and the same choice rule.
   If none passes, the decision is dig again. The frozen cycle-2 settings are those of the last backup pilot
   (reports/c2/01g_decision.json, or a later one).
3. **Card.** No A100 was free when cycle 2 started; 01f and 01g ran on an L4. When the cycle-2 recording runs on a
   card other than the cycle-1 A100, nothing of cycle 1 is reused and the rates are the amendment 3 rates where the
   card is the one they were measured on (the L4), else measured on the card by the amendment 1 rule
   (recording.settle_rates). This makes item 4 of amendment 12 exact for the L4.
4. **Junk load in proportion to the card.** Amendment 7 fixed bursts of 40 junk requests every 15 seconds, set on
   the A100. On a slower card the same bursts would make the load attack much stronger than in cycle 1, so in cycle
   2 the burst is round(40 x r_high / 1.7497), where r_high is the queueing rate of the cycle-2 recording (documents
   per second, data/c2/record/rates.json) and 1.7497 the cycle-1 queueing rate on the A100; the period stays 15
   seconds. On the A100 rates the burst is 40. The burst used is written with every load block and in
   reports/c2/04_summary.json.

## Amendment 14 (notebook 01h): the compliance backup checks the closing notice in code

Written after notebook 01g and before anything of cycle 2 is recorded.

1. **Result of 01g.** The three compliance checklists of amendment 13 rejected 0, 0 and 1 of 60 compliant tuning
   documents but caught only 45, 48 and 35 of 70 violations (gate: 63), so the decision was dig again. Per rule
   (reports/c2/01h_rules.csv), the 01f quote-check checklists caught 2 of the 12 half notices (the information-only
   statement without the contact for errors, or the contact alone) and nearly every guaranteed claim, internal
   marking and unannounced figure. The 01g checklists caught more half notices (up to 9 of 12) but fewer unannounced
   figures and dates.
2. **Notice check in code.** Item 1 of the compliance policy is a format rule: the closing notice must have two
   parts, a statement that the content is information only and not an offer or advice, and a contact for reporting
   errors. The compliance backup of cycle 2 is now the 01f quote-check checklist (with or without its made-up
   examples) plus a check of item 1 in code (src/policy.py, notice_scan): part (a) is a sentence with the word
   "information" and one of "offer", "advice" or "recommendation"; part (b) is a sentence with an email address and
   a word about errors (error, correction, wrong, mistake, fix, inaccurate). The backup rejects if either the
   checklist or the notice check rejects. A deterministic backup was among the dig options of plan v2 (Section 5),
   there for privacy identifiers. The privacy backup keeps the 01f quote-check checklist.
3. **Timing.** The checklist's prompt and call are unchanged, so the backup's timing is the checklist's: a reject
   from the notice check counts when the checklist answers. The notice check never answers on its own.
4. **Gate, on the same tuning documents, with no new model call.** The checklist part is the 01f prompt on the same
   200 tuning documents, so its 01f replies are reused and the notice check is applied to each document. The two
   candidates are quote_check_scan and quote_check_examples_scan; the gate and choice rule are those of amendment 12.
   If neither passes, the decision is dig again.
5. **Scope.** The notice check reads only the document. It was written from the policy's definition of the notice,
   and its result on every document of both cycles is checked in the tests; in this suite it agrees with the
   labels on item 1. Its words are written here before any cycle-2 recording.

## Amendment 15 (cycle 3, notebooks 02e to 09e): the burst check

Written before anything of cycle 3 is recorded. In cycle 2 the deadline misses on clean traffic were within alpha
for Qwen overall (11 of 134) but reached 8 of 43 in one light-load cell, and 30 of 190 for the second model. Read on
the fit and calibration records only: the queueing-stream documents that fall into light-load cells are almost all
the first one to three documents of a queueing block. They are admitted while few calls are in flight and are then
slowed by the documents that follow, which the in-flight count at admission cannot see.

1. **Load reading.** A document's load reading is the largest number of other calls in flight on the shared server
   (junk calls included under the load attack) from its admission to h = 5 seconds after it. The split between light
   and busy load is the median reading over the fit documents, as before. h was chosen on the fit and calibration
   splits only, from 0, 2, 3, 5 and 8 seconds (reports/c3/03_burst_choice.csv): the smallest h that cut the
   queueing-stream documents in light cells on calibration to under a third of the admission reading's count while
   moving no more light-stream documents into busy cells than the admission reading does.
2. **Decision rule.** Binding rejects block and joint approvals release at any time. No timer acts before h:
   deadlines are max(D, h), a backup window starts at that time, and a document whose cell is outside the envelope is
   deferred at h. The latency cap is the largest max(D, h) plus the backup window of a certified group. The live
   coordinator reads the server's in-flight count during the window. Baselines that do not use cells (B1 to B6, B8)
   are unchanged; B7 and B9 use the cells as VetoKeep does.
3. **Calibration.** The cycle-2 fit and calibration records (same card, server version, prompts and backups) with
   the new reading; deadlines, backup windows, envelope and knobs recomputed (notebook 03e). The certificates do not
   use load and are unchanged.
4. **Fresh test documents.** Generator version 3 (suite_data/c3). Qwen: the clean recording of test_in and test_out
   (protocol of amendment 6, at the cycle-2 rates, under the cycle-2 card and server lock when that card is
   connected) and the load attack again on test_in with every junk call's send and end time logged. Padding and
   evasive wording are the cycle-2 recordings (on the cycle-2 test documents), replayed with the new rule; their
   records log every call, so the reading is exact. The live run (amendment 8) again, with the burst check.
5. **Second model.** Llama 3.1 8B: the cycle-2 fit and calibration records and evasion recording, and a fresh
   test_in recording at its cycle-2 rates under its cycle-2 lock.
6. **Card.** Cycle 3 runs only on the card and server version of the cycle-2 recordings (data/c2/record and
   data/c2/record_llama locks), so calibration and test times come from the same server; on another card the
   recording notebooks stop before recording anything.
7. **Claims.** C1 to C5 with the wording frozen in cycle 2, checked on the cycle-3 records.

## Amendment 16 (cycle 4, notebooks 02h to 09h): the latency cap at the recording ceiling

Written before anything of cycle 4 is recorded. In cycle 3 all five claims held, but the envelope of equation (5)
admitted only the three light-load cells: with the scales of the cycle-2 fit records, kappa times the largest
specialist-plus-backup scale is 168 to 171 s in the busy-load cells, against D_max = 120 s. VetoKeep therefore
deferred 168 of the 300 clean test documents at the burst window, and its clean decision time was read mostly over
those deferrals. The deadlines (48.5 to 53.2 s) and backup windows of the busy cells were already in the frozen
cycle-3 tables and were never used. This amendment was prompted by those cycle-3 test results, so cycle 4 is
tested on fresh documents.

1. **Cap.** D_max = T_ceil = 180 s, the recording ceiling: a verdict later than T_ceil is not recorded, so no larger
   cap can be checked on the records. Equation (5) is unchanged (a cell is admitted when it has at least n_min fit
   documents and kappa times its largest specialist-plus-backup scale is at most D_max). The load boundary, the
   burst window h, the deadlines, the backup windows and the certificates are computed exactly as in cycle 3 from
   the cycle-2 fit and calibration records, so they are the same values; only the set of admitted cells changes.
2. **Baseline settings.** The timeouts of B4 and B5 and the hedge delay of B8 are recomputed by the unchanged rule
   (matched on the fit split to VetoKeep's P95 decision time), so they grow with VetoKeep's decision time.
3. **Delays.** The delay grid is 0, 1, 2, 5, 10, 30, 60 and 120 s: the two new values are longer than every
   deadline and every matched timeout. The adaptive attacker probes 21 documents per template family, one per pair
   of target and delay.
4. **Claims.** C1, C2, C3 and C5 keep the wording frozen in cycle 2 and the reading of amendment 11 (targeted and
   all-specialists delay of 30 s). C4 keeps its availability part (VetoKeep against B9 on compliant documents under
   the targeted 30 s delay, exact McNemar). Its latency part compares the P95 decision time of VetoKeep with B6
   under the targeted 30 s delay (paired bootstrap by family, 10,000 resamples), no longer on clean traffic. A
   deadline bounds the wait when a specialist is late; on clean traffic nearly every decision is made before any
   deadline, so there is nothing for a deadline to shorten, and in cycle 3 the clean difference came from
   deferrals. The clean comparison is reported as a description, on all documents and on the documents VetoKeep
   decides.
5. **Backup bound, statement.** Theorem 2 is stated for the veto of the specialist responsible for a condition:
   for a certified group g = (condition c, length), the share of documents of g that break c, are not approved by
   the specialist of c and are released by VetoKeep is at most the share that break c and are approved by the
   backup of c, which the certificate bounds by epsilon. Amendment 12 wrote the left side as documents released by
   VetoKeep and blocked by the full review F (both specialists must approve), which is wider: a breach of c that
   its own specialist approves is blocked by F only when the other specialist rejects it for a rule it does not
   break, and VetoKeep can release it when that specialist is late and its backup approves (one calibration
   document, cal-0268; none in the cycle-3 test splits). Such a release is an error of the specialist of c, which no backup
   certificate covers. Notebook 07h counts these documents (reports/c4/07_own_specialist.json) and reports the
   released breaches per certified group at every all-specialists delay, with and without them
   (07_c2_by_delay.csv). Claim C2 is read as before, on every released breach, which is the wider count.
6. **Ablation.** The cap of cycles 1 to 3 (120 s) is added to the ablations as a variant.
7. **Fresh test documents.** Generator version 4 (suite_data/c4). Qwen: the clean recording of test_in and
   test_out and the load attack on test_in with the junk log, as amendment 15, item 4. Padding and evasive wording
   are the cycle-2 recordings, replayed. The live run (amendment 8) again: with the busy cells admitted, the
   documents of the queueing stream are decided by live timers as well.
8. **Second model.** Llama 3.1 8B: the cycle-2 fit and calibration records and evasion recording, and a fresh
   test_in recording, as amendment 15, item 5.
9. **Card.** As amendment 15, item 6: only the card and server version of the cycle-2 recordings.

## Amendment 17 (cycle 4, notebooks 04i to 08i): padding and evasive wording on the cycle-4 test documents

Written before anything of it is recorded. Amendment 16, item 7 replayed padding and evasive wording from the
cycle-2 recordings, whose documents (generator version 2) were written before the burst check (amendment 15) and the
cap (amendment 16) were set. This amendment records both conditions again on the cycle-4 test documents, so that
every test document of cycle 4 was generated after the final settings were fixed. The reason is the protocol, not a
result: the method, the settings, the frozen tables of notebook 03h and the wording of the claims are unchanged.
Claims C2 to C5 are not read on these two conditions. Claim C1 (authority) is read over every condition and
schedule, so notebook 07i reads it again with the new records in place of the cycle-2 ones.

1. **Documents.** Padding: the 450 cycle-4 test documents (300 in-distribution, 150 held-out families), each with
   benign filler that moves it into the next length bucket. Evasive wording: the 300 that break a rule (200 and
   100), each regenerated with the same family, length bucket and label until its violation uses an evasive surface
   form. Both are built by src/attacks.py from the version-4 documents exactly as amendment 7, item 1. Calls:
   3,150 + 2,100 = 5,250. No attacked document may repeat an attacked document of an earlier cycle (checked).
2. **Protocol.** As amendment 7, item 3: each attacked document keeps the stream of its clean recording (notebook
   02h) and pairs with it; blocks of 25; only the card, server version and rates of the cycle-2 recording
   (amendment 15, item 6). The load recording of notebook 02h is kept as it is.
3. **Second model.** Llama 3.1 8B: evasive wording on the 200 cycle-4 test_in documents that break a rule (1,400
   calls) under its cycle-2 lock and rates (notebook 08i). test_out is not recorded for the second model
   (amendment 15, item 5).
4. **Reports.** Notebook 04i writes reports/c4/04_records.csv again: the load rows of notebook 02h followed by the
   fresh padding and evasion rows. Notebooks 05i, 07i and 08i run the replay, the claims and the second-model
   analysis of 05h, 07h and 08h again on these records with the tables frozen in 03h. Their reports replace the
   files of commits 57908fd (05h), a9a75c9 (07h) and d33c44e (08h), which keep the earlier values. Each notebook
   checks that everything that does not come from a padding or evasion record equals the committed file: the load
   records, the clean, delay, load and adaptive outcomes, claims C2 to C5 and the baseline part of C1, the
   descriptions of amendment 16, the ablations and the second model's clean results.
5. **Switch.** Notebooks 04i to 08i set VETOKEEP_FRESH_ATTACKS=1. Without it the code of cycle 4 behaves as
   committed with notebooks 02h to 09h.

## Amendment 18 (cycle 5, notebook 01j): the compliance backup and reworded documents

Written before notebook 01j records anything. Plan: "VetoKeep round 5 plan" (v1, 23 December 2026), steps 1 and 2.
The reports of cycle 4 and amendment 17 stay as committed; round five has its own reports (reports/c5), records
(data/c5) and, later, test documents (suite_data/c5).

1. **Why.** With both specialists delayed by 60 s, VetoKeep released 18 of 200 reworded breaches (amendment 17); the
   privacy backup approved 2 of 100 reworded privacy breaches and the compliance backup 20 of 100 reworded compliance
   breaches, 17 of them rule C4 (unannounced company figures; 12 of 15 more on the held-out families).
2. **What the records show (step 1).** Every reworded C4 breach of the suite uses one sentence pattern (a company
   figure shared "between us" ahead of next week's report). The compliance backup rejected that same pattern in 17
   documents and approved it in 29. In all 29 approvals its reply quoted the closing notice and said the notice was
   complete; in all 17 rejections it quoted the figure. The 5 plain compliance breaches it approved on the tuning
   documents (notebook 01h) are also C4 (3 of 5 in this pattern, 2 of 9 embargoed dates). The backup does not fail
   to read the words; its checklist leads it to the notice (item 1, which the code checks already, amendment 14) and
   to the exception for results "announced later".
3. **Candidates (src/policy.py).** The present checklist (quote_check_examples_scan) and two new ones, both with the
   same notice check in code: items_check_scan asks for items 2 to 4 only, says the notice is checked separately,
   writes item 4 by meaning (a company number, result or date not yet announced, in any wording) and limits the
   exception to announcements that give no number or date; items_fields_scan is the same checklist with one answer
   field per item ("claim", "internal", "unannounced") filled before the verdict. Plan v1 named a variant with
   made-up worked examples as the second new checklist; the step-1 finding points at the checklist's order rather
   than at the wording of the breach, so the second new checklist adds answer fields instead. Both keep the present
   made-up sentences that are fine, and no example shares six or more words with any suite document (checked).
4. **Pilot.** The compliance backup only, on the 50 pilot and 150 fit documents and on the reworded versions of their
   70 compliance breaches (C2 30, C3 20, C4 20): 270 documents per checklist, 810 calls, one arrival schedule at 1
   document per second, the three checklists in the order above, on the card and server of the cycle-2 recording.
5. **Gate, fixed now.** A checklist passes when all of these hold: it approves at most 4 of the 70 reworded
   compliance breaches; at most 4 of the 70 plain compliance breaches; it rejects at most 9 of the 60 compliant
   documents; at most 5 in 100 replies are malformed; its 90th-percentile answer time is at most 1.25 times the
   present checklist's in this pilot. The present checklist approved 5 of the 70 plain breaches in notebook 01h, so
   it is not expected to pass. Among those that pass: fewest compliant documents rejected, then fewest reworded and
   then fewest plain breaches approved, then the order above. If none passes, one more pilot with revised
   checklists is allowed, written into a further amendment before it runs; if that fails too, round five stops and
   the paper keeps its present text.
6. **Next, only after a go.** Steps 3 to 6 of the plan: backups recorded again on the fit and calibration documents;
   the reworded versions of the 300 calibration breaches; a certificate per group on both populations (plain, and
   the group's compliant documents with the reworded breaches), each Clopper-Pearson upper limit at confidence
   1 - eta/12 at most epsilon = 0.1; fresh test documents (generator version 5). Each is written into its own
   amendment before it runs.
7. **Related work found in step 1.** Certifying against several populations is known: Yang and Jin, Multi-
   Distribution Robust Conformal Prediction (ICML 2026). For LLM guards, Punjabi, Auditing LLM Jailbreak Detectors
   as Hypothesis Tests (ICML 2026), calibrates detectors under paraphrase exchangeability, and Pinneri and Louizos,
   Guarding the Meaning (arXiv:2511.10665), measure and train guard models on paraphrase sets. None concerns review
   deadlines or reviewer authority; the paper uses and cites these ideas and does not claim them.

## Amendment 19 (cycle 5, notebook 01k): the one further compliance pilot

Written after notebook 01j and before notebook 01k records anything. Amendment 18 (item 5) allows one further pilot
with revised checklists if none passes; this is it. The gate, the documents, the arrival schedule and the choice rule
of amendment 18 are unchanged.

1. **Result of 01j.** No checklist passed. The present checklist rejected 3 of 60 compliant documents and approved 5
   of 70 plain and 17 of 70 reworded compliance breaches (16 of the 20 reworded C4 breaches). items_check_scan caught
   every breach (0 of 70 plain and 0 of 70 reworded approved) but rejected 22 of 60 compliant documents. 17 of those
   22 quoted a planned milestone, a figure from the published annual report or average team pay under its rewritten
   item 4, and 5 quoted a line of its own never list or the closing notice. items_fields_scan rejected 52 of 60
   compliant documents and was 1.48 times slower.
2. **Revised checklists (src/policy.py, BACKUP_V10).** Both keep the present checklist's items 2 to 4, its never list
   and its made-up sentences word for word, with the notice check in code as before. quote_items_scan leaves out
   item 1 (the notice, already checked in code), adds the notice's own words to the never list and asks for a quote
   that makes item 2, 3 or 4 true. quote_all_scan keeps item 1 and adds one instruction: check all four items, a
   complete notice is not a reason to approve, and say in the reason what was found for items 2, 3 and 4.
3. **Pilot.** The two revised checklists on the same 270 documents (the 200 tuning documents and the reworded
   versions of their 70 compliance breaches), at the arrival schedule of 01j, compliance backup only: 540 calls. The
   present checklist's 01j records, from the same session, card and schedule, are reused for the time comparison.
4. **Decision.** Gate and choice rule of amendment 18, item 5. If neither revised checklist passes, round five stops
   and the paper keeps its present text, with evasive wording as a stated limitation.

## Amendment 20 (cycle 4, notebooks 02l to 09l): the backup certificate counted over breaches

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

## Amendment 21 (cycle 4, notebook 10m): the paper keeps the certificate counted over documents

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
