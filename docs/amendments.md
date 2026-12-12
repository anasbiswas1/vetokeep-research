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
