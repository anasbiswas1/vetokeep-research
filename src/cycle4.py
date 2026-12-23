"""Cycle 4 (amendment 16): the latency cap at the recording ceiling, so that the busy-load cells are admitted.

Cycle 4 keeps everything of cycle 3 (the burst check, the cycle-2 fit and calibration records, backups and
certificates) and changes one setting, D_max, from 120 s to T_ceil = 180 s. The test documents are fresh (generator
version 4); the reports go to reports/c4. The records are assembled by the functions of cycle3.py, which read the
cycle from config.
"""
from __future__ import annotations

import config

EXAMPLE_DELTA = 60.0      # delay of the worked-example figure: the smallest delay of the grid beyond every deadline


ATTACK_POLICIES = ("VetoKeep", "B1", "B4", "B6", "B7", "B9")     # outcomes against the delay: B6 added, the policy
                                                                 # the latency part of C4 is read against
TABLE_SCHEDULES = (("", 0.0, "Clean"), ("violated", 30.0, "Targeted delay 30 s"),
                   ("violated", 60.0, "Targeted delay 60 s"), ("all_primaries", 30.0, "All specialists 30 s"))


def example_delta() -> float:
    """The delay drawn in the worked example: 30 s in cycles 1 to 3, 60 s from cycle 4 on."""
    return EXAMPLE_DELTA if config.CYCLE >= 4 else 30.0


AMENDMENT_16 = """## Amendment 16 (cycle 4, notebooks 02h to 09h): the latency cap at the recording ceiling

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
"""
