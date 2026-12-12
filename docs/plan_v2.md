# Late Vetoes: Certified Deadlines and Backup Authority for Multi-Agent LLM Review

*Plan v2, 12 December 2026. Notebook 00 writes this plan into the repository as docs/plan_v2.md; later changes go to docs/amendments.md and this file is not edited.*

Research and experimental plan, version 2 (replaces the plan in the v1 literature review report). 12 December 2026.

Working names, all placeholders for the author to set: method **VetoKeep**, repository **vetokeep-research**, Drive root **VETOKEEP_Research**, document suite **outbox**.

# 0. What changed from v1

The technical review of 12 December 2026 found that the v1 decision rule can itself cause the failure the paper is about. That finding is correct and was reproduced: the review's own check script runs and gives its stated numbers, and an independent enumeration gives the same five BLOCK to RELEASE flips on its grid (Appendix A). The v1 summary line "timing cannot cause release" was wrong. In v1 a backup could approve before the late specialist's rejection arrived, and an adviser could block only when it happened to be fast.

v2 keeps the paper's central idea (a reviewer holding the veto is the one a deadline drops) and changes the method around one question: **once the specialist is late, who may speak for it?** Each review point was checked against the evidence. 21 points hold, 2 hold in part, and 4 additions of our own come from the same check.

| **\#** | **Review point**                                                                                                                     | **Verdict** | **What v2 does**                                                                                                                                                                                                                                                                                        |
|--------|--------------------------------------------------------------------------------------------------------------------------------------|-------------|---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| 1      | A delayed privacy reject lets the backup approve first, so release replaces block. An adviser reject moved late also allows release. | Holds       | Advisers become informational. A backup may stand in only where its authority is certified (Section 4.3). Theorem 1 states exactly when timing can change a decision.                                                                                                                                   |
| 2      | Lemma 0 claims more than its argument shows.                                                                                         | Holds       | Replaced by Lemma 1, an incomplete-evidence statement.                                                                                                                                                                                                                                                  |
| 3      | Compare strict approval and backup substitution under the same authority rules.                                                      | Holds       | Strict approval with certified deadlines is baseline B9. The v1 rule (adviser veto only when fast) is kept only as baseline B7.                                                                                                                                                                         |
| 4      | Proposition 2(iii) bound max(beta_p, beta_b) is wrong; counterexample gives 20% from two 10% reviewers.                              | Holds       | Counterexample checked. Replaced by Theorems 1 and 2: the risk is bounded by how often the backup approves what the primary rejects.                                                                                                                                                                    |
| 5      | Narrow Proposition 1; keep the joint maximum score.                                                                                  | Holds       | Proposition 3 states marginal exceedance within a pre-fixed cell. A timely reject counts as on time.                                                                                                                                                                                                    |
| 6      | Admitting cells after calibration breaks coverage; deferral bound must include refused cells.                                        | Holds       | Simulation: tables admitted by their own threshold miss 23.6 in 100 at a 10 in 100 target. The envelope is now fixed from the fit split before calibration (equation 5).                                                                                                                                |
| 7      | Drop equation (10), the product of miss rates.                                                                                       | Holds       | Dropped. Shared congestion makes misses correlated.                                                                                                                                                                                                                                                     |
| 8      | The timer alarm p-value is 7/61 at the moment of the miss, and every strict miss fires: the alarm is the miss itself.                | Holds       | Alarm and its detection claim removed. Lateness, overload and envelope refusals are logged separately as counts.                                                                                                                                                                                        |
| 9      | Overlap with Starving the Check is substantial (maximum over cuts, then per-cell conformal quantile).                                | Holds       | The deadline is presented as the time version of that construction and is not claimed as new. The contribution moves to backup authority.                                                                                                                                                               |
| 10     | Six prior works to add.                                                                                                              | Holds       | All six checked and added to Section 2. One description corrected: Late but Valuable studies a safe fallback action after a missed deadline in laboratory automation, not a backup reviewer.                                                                                                            |
| 11     | When Majority Vote Hurts reports AAAI-27 acceptance; its +0.084 interval includes zero.                                              | Holds       | Both corrected in Section 2.                                                                                                                                                                                                                                                                            |
| 12     | Primary question: how often does the decision change when only receipt time changes?                                                 | Holds       | This is outcome TIR (equation 11) and claims C1 and C2.                                                                                                                                                                                                                                                 |
| 13     | The random-three comparison depends on the event.                                                                                    | Holds       | Exclusion statistics are defined on single-veto documents and are descriptive only.                                                                                                                                                                                                                     |
| 14     | Choose the target role before seeing votes; targeting the observed rejector is an oracle.                                            | Partly      | Targeting by observed vote is an oracle. But the attacker wrote the document and knows which rule it broke, so targeting the primary of that rule is a realistic, pre-chosen target. v2 uses it as the main target, plus a random role and all primaries.                                               |
| 15     | Separate verdict lateness from role lateness (Rubin's missing-data framework).                                                       | Holds       | Descriptive analysis within role, length, load and model; verdict-first against rationale-first; randomised dispatch order.                                                                                                                                                                             |
| 16     | Gate A has weak power; Gate B cannot reach p \< 0.05 at 20 cases.                                                                    | Holds       | Both gates removed. The pilot is now a feasibility gate on yields (Section 5), not a significance test.                                                                                                                                                                                                 |
| 17     | H2 rejects well-calibrated policies (3.4 in 100 chance to pass at alpha 0.10).                                                       | Holds       | Replaced by a pooled falsification test (claim C3). Per-cell rates are descriptive.                                                                                                                                                                                                                     |
| 18     | All-wait never defers; do not test on interpolated sweeps.                                                                           | Holds       | Comparisons use actual settings chosen on the fit split and run on the test split (claim C4).                                                                                                                                                                                                           |
| 19     | Implementation: monotonic clock, unbound c in algorithm line 8, ties, one atomic terminal state, watchdog allowance.                 | Holds       | Algorithm 1 rewritten with an explicit role-to-condition map and a fixed batch order. Timer overrun is measured live (claim C5).                                                                                                                                                                        |
| 20     | Replay only where the causal comparison holds; backups change load.                                                                  | Holds       | Primaries and advisers are recorded under load without backups; backups in a separate pass; a live validation notebook checks replay.                                                                                                                                                                   |
| 21     | v1 needs 15,960 calls before attacks and 91,560 with them.                                                                           | Holds       | Arithmetic confirmed. v2: one family first, delay attacks in replay only, four recorded attack conditions on the test split; about 22,000 local calls for Qwen.                                                                                                                                         |
| 22     | Reframe as "When Backups Override Security Vetoes" with a finite-sample audit.                                                       | Partly      | Adopted: the disagreement lemma (Theorem 1) and the rule "substitute only where a disagreement test passes", which becomes the method. Not adopted: the new title and the audit framing; the paper stays a method paper. Their audit covers a finite set of schedules; Theorem 2 covers every schedule. |
| 23     | Pilot first, one family, same-family checklist backup.                                                                               | Holds       | Notebook 01 is the pilot and gate G1.                                                                                                                                                                                                                                                                   |
| A      | Added: how can an attacker slow only one reviewer?                                                                                   | New         | Threat model names two vectors: the specialist's own retrieval or tool route (ChronosAttack style) and content aimed at one role.                                                                                                                                                                       |
| B      | Added: self-overlap with AppealBound.                                                                                                | New         | Both projects bound how often a second agent approves what a first agent rejected. Stated in Section 2.3; check before both go ahead.                                                                                                                                                                   |
| C      | Added: verdicts may change with server load.                                                                                         | New         | Theorem 2 assumes fixed verdicts. vLLM batching is not bit-exact, so verdict changes between load levels are measured (notebook 06).                                                                                                                                                                    |
| D      | Added: content written to slip past the backup.                                                                                      | New         | Outside the certificate. Measured as its own attack condition with published evasion patterns, no learned optimiser.                                                                                                                                                                                    |

# 1. Problem and contribution

Several LLM reviewers check a document before it leaves the organisation. Two are binding specialists, privacy and compliance. They read the full policy, so they are slow. To keep latency low, real systems stop waiting: they act on the first answers, let a timeout count as approval, or let a quick backup stand in. If the specialist was about to say no, its veto is lost. An attacker who can slow the specialist can make this happen on purpose. Waiting for ever is no answer either, because then the same attacker stalls every document.

**Key observation.** Once a binding reviewer is late, any rule that releases has let something else speak for it, and any rule that does not release must wait, defer or block (Lemma 1). So the real decision is about authority: may this backup speak for this specialist on this kind of document? VetoKeep answers that question from data, with a guarantee, and defers at a certified deadline wherever the answer is no.

**Contributions.**

1.  **Authority rule with an exact timing theorem (Theorem 1).** For every arrival schedule, a release that a complete strict review would block can only happen where a certified backup approved and the specialist rejected. Where no backup is certified, timing can never turn a block into a release.

2.  **Certified backup authority (Theorem 2).** A label-free, finite-sample bound on timing-induced release that holds for every delay schedule, including one chosen per document by an attacker who knows the document. No ground-truth labels are needed to certify.

3.  **Certified deadlines (Propositions 3 and 4).** Per-cell conformal deadlines on trusted features (the time version of the closure reserve in Starving the Check) bound clean deferral by alpha and cap decision time.

4.  **Evaluation under timing attacks.** A document-release panel on open-weight models with route-delay, load, role-targeted slowdown and backup-evasion attacks, record-once replay plus live validation.

# 2. Related work and overlap

## 2.1 Closest work

| **Work**                                                                                       | **What it does**                                                                                                                                                                      | **What it leaves open for this paper**                                                                           |
|------------------------------------------------------------------------------------------------|---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|------------------------------------------------------------------------------------------------------------------|
| From Shield to Target, arXiv 2606.14517 (2026)                                                 | Reasoning-extension slowdown of LLM guards; names the fail-open versus fail-closed dilemma; a 30 s allow-on-timeout is bypassed.                                                      | One guard, no panel, no backup authority, no calibrated deadline.                                                |
| ChronosAttack, arXiv 2609.27857 (2026)                                                         | Attacker delays authentic tool results so the agent decides on a different order of the same evidence.                                                                                | Targets an agent's choice, not which reviewer's veto counts.                                                     |
| Who May Overrule the Agent?, arXiv 2611.05390 (2026)                                           | Evidence-gated authority: a reviewer may replace a decision only with a valid record of a rule violation; empirical, two open models.                                                 | No timing or arrival order; no guarantee. Our question is who holds authority when the binding reviewer is late. |
| Late but Valuable, arXiv 2611.11910 (2026)                                                     | LLM answers in lab automation miss hard deadlines and a safe fallback runs; raising concurrent requests from 8 to 56 on one GPU cut on-time thinking answers from 79.2 to 1.4 in 100. | Not security, no reviewers. Useful evidence that server load drives lateness.                                    |
| Stop Means Stop, arXiv 2607.14166 (2026)                                                       | Approval gates, cancellation and timeouts in six agent frameworks leak side effects; SOUNDGATE enforces hold-until-decided.                                                           | Enforcement of a decision, not which verdicts make it. We assume an enforcing gate and cite it.                  |
| Evidence-Bound Action Warrants, Inventions 11(6):128 (2026)                                    | Deterministic gateway with ledger quorum and a response-time budget; calibrates confidence scores.                                                                                    | Calibrates evidence confidence, not reviewer response times; simulation only.                                    |
| Das, draft-das-evaluator-appointment-authority-00 (IETF individual draft, 2026)                | Mandatory reviewers; a round is complete only with every mandatory vote; dissent must not be averaged away.                                                                           | A proposal with no standing; no deadlines in Section 7.18 as far as could be read.                               |
| Lacuna proposal: Deadline Bias in Decentralized LLM Evaluation Committees                      | Public hypothesis that late judgments differ systematically; plans reweighting and a stopping rule.                                                                                   | No results; quality judging, not security vetoes.                                                                |
| Aegean, arXiv 2512.20184 (2025)                                                                | Quorum early termination that cancels stragglers.                                                                                                                                     | No security verdicts; does not ask who was cancelled.                                                            |
| Safe to Omit, arXiv 2611.23570 (2026)                                                          | Certified rule for skipping a helper's message so the answer rarely changes.                                                                                                          | Target is an unchanged answer on QA, not a lost veto; no adversary.                                              |
| When Majority Vote Hurts, arXiv 2612.11523 (AAAI-27)                                           | Majority judge panels can trail one judge on adversarial AgentDojo traces (+0.084, interval includes zero).                                                                           | No timing.                                                                                                       |
| Correlated Failures of AI Approval Monitors, arXiv 2610.29178 (2026)                           | Safety and liveness of monitor aggregation rules under monitors that fail together.                                                                                                   | No timeouts or substitution. Relevant to primary and backup failing together.                                    |
| Semantic Quorum Assurance, arXiv 2606.08021 (2026)                                             | Validator quorum with archetype vetoes for infrastructure changes.                                                                                                                    | No handling of late or missing validators is described.                                                          |
| Budgeted Act-or-Defer, arXiv 2606.29654 (ICML 2026); Conformal Social Choice, arXiv 2604.07667 | Certified act-or-defer for multi-agent deliberation.                                                                                                                                  | Uncertainty about the answer, not about who answered in time.                                                    |
| Pegasus, arXiv 2612.06197 (2026)                                                               | Probabilistic latency bounds for services; split-conformal baseline breaks under bursty arrivals.                                                                                     | Services, not reviewers. Evidence that load attacks break latency calibration.                                   |
| Dean and Barroso, The Tail at Scale, CACM 2013; Saltzer and Schroeder 1975                     | Hedged backup requests; fail-safe defaults.                                                                                                                                           | Backup dispatch and fail-closed defaults are classical and are cited, not claimed.                               |

## 2.2 Gap

Taken: slowdown and delay attacks, the fail-open dilemma for one guard, quorum early stopping, mandatory reviewers, hedged backups, and conformal latency bounds as a technique. Open, as far as this check reached: a guarantee on **who may speak for a late binding reviewer**, holding for every delay schedule, together with certified deadlines on trusted features. Priority is not proven; the related-work table is updated again before writing.

## 2.3 Overlap with the author's own work

- **Starving the Check (ICCIDS 2027, accepted).** Task-level maximum score, then a per-cell conformal quantile, with record-once replay. VetoKeep's deadline uses the same construction in time. The paper says so in the introduction and does not claim it.

- **AppealBound (plan v1, 11 Dec 2026).** Certified reversal of blocked tool calls by a second agent. Both projects bound how often a second agent approves what a first agent rejected. This note rests on the short project record, not on the AppealBound plan itself; compare the two certificates before both proceed, and keep VetoKeep's claim on the timing theorem and schedule-uniform bound.

# 3. Threat model

| **Element**               | **Specification**                                                                                                                                                                                                                                                                                                                                                                                                                                                                    |
|---------------------------|--------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| Assets                    | Integrity: no document that breaks a rule is released. Availability: compliant documents are released within the latency cap. Cost: backup calls and tokens.                                                                                                                                                                                                                                                                                                                         |
| Attacker controls         | \(1\) Timing of one reviewer's input. Specialists fetch their own material (policy retrieval, a records lookup, a linked attachment); the attacker slows that route, ChronosAttack style, without changing content. (2) Load on the shared model server: request rate and burstiness. (3) Document content, including payloads aimed at one role that make it reason longer, and padding. (4) The attacker knows which rule its document breaks and sees release and defer outcomes. |
| Attacker cannot           | Forge or change verdicts (authenticated channel); change the coordinator, its configuration or its calibration data (collected offline on trusted documents); change trusted measurements (length counted by the coordinator's tokenizer, load read from the server's in-flight counter); read reviewer state.                                                                                                                                                                       |
| Goals                     | G1 release a violating document. G2 stall or defer compliant documents. G3 inflate cost.                                                                                                                                                                                                                                                                                                                                                                                             |
| What the guarantees cover | Theorem 1 holds for every schedule. Theorem 2 covers attackers who control timing and load. Content written to slip past the backup, and content that persuades the primary itself, are outside the certificate; the first is measured as its own attack, the second releases under every policy and is reported apart from timing effects.                                                                                                                                          |

# 4. Method: VetoKeep

## 4.1 Roles and authority

- **Binding conditions** C = {privacy, compliance}. Each condition c has a primary reviewer p(c), the specialist with the full policy text, and a backup b(c), a short condition-only checklist on the same model family sent on a separate route.

- **Advisers** (general, formatting, content) are informational. Their verdicts are logged and sent to the human queue; they never decide release. This removes the v1 flaw where an adviser's veto counted only when it was fast.

- **Any binding reject blocks**, whether it comes from a primary or a backup.

- **Trusted cells.** Deadline cell k = (length bucket, load bucket), 3 x 2 = 6 cells. Substitution group g = (condition c, length bucket), 2 x 3 = 6 groups.

## 4.2 Certified deadlines

T\_{r,i} is the time from dispatch to a complete, parseable verdict of reviewer r on document i. A malformed answer, or no answer before the recording ceiling, sets T = infinity. Three splits are used: fit, calibration and test, all from clean recordings. Conformal here means the deadline is set at a fixed rank of past scores, so that a new clean document misses it with probability at most alpha.

> q̂<sub>r,k</sub> = Quantile<sub>0.9</sub> { T<sub>r,i</sub> : i ∈ fit, k(i) = k }, with 0 \< q̂<sub>r,k</sub> \< ∞ (1)
>
> s<sub>i</sub> = max<sub>c ∈ C</sub> T<sub>p(c),i</sub> / q̂<sub>p(c),k(i)</sub> (2)
>
> λ̂<sub>k</sub> = the ⌈(n<sub>k</sub> + 1)(1 − α)⌉-th smallest s<sub>i</sub> in cell k (∞ if that index exceeds n<sub>k</sub>) (3)
>
> D<sub>c,k</sub> = λ̂<sub>k</sub> · q̂<sub>p(c),k</sub>; backup deadline D<sup>b</sup><sub>c,k</sub> from the backup's own times in the same way (4)
>
> E = { k : n<sub>k</sub> ≥ n<sub>min</sub> and κ · max<sub>c</sub> ( q̂<sub>p(c),k</sub> + q̂<sub>b(c),k</sub> ) ≤ D<sub>max</sub> }, fixed on the fit split before calibration (5)

A cell outside E defers every request. Because E uses only the fit split, admitting a cell does not depend on its calibration scores, which is what the review's selection example breaks. The maximum in (2) controls both primaries with one rank, so no union bound is needed and the two specialists may be correlated.

## 4.3 Certified backup authority

Backups are recorded on every calibration document in a separate pass. For condition c and length bucket l, count the documents where the primary rejects (or is malformed, counted as a possible reject) while the backup approves:

> d<sub>c,l</sub> = Σ<sub>i ∈ cal, l(i) = l</sub> 1\[ V<sub>p(c),i</sub> ∈ {reject, malformed} and V<sub>b(c),i</sub> = approve \] (6)
>
> U<sub>c,l</sub> = one-sided exact (Clopper–Pearson) upper limit of d<sub>c,l</sub> / n<sub>l</sub> at confidence 1 − η / \|G\| (7)
>
> G<sub>sub</sub> = { (c, l) : U<sub>c,l</sub> ≤ ε } (8)

The Clopper–Pearson limit is the exact upper limit of a rate given a count. No labels are needed: disagreement is observable on unlabelled traffic. Plan values: alpha = 0.10, epsilon = 0.10, eta = 0.05 over \|G\| = 6 groups. With 150 calibration documents per group, a group is certified if it shows at most 6 disagreements (Appendix A).

## 4.4 Decision rule

For document x in cell k with length bucket l, under schedule sigma:

> π(x; σ) = DEFER at once if k ∉ E; BLOCK at the first binding reject; RELEASE when every c is satisfied; DEFER when any c's window closes unsatisfied (9)

Condition c is satisfied by an approval from p(c) inside its window. If p(c) is silent at D\_{c,k}: when (c, l) is in G_sub, b(c) is sent and the window extends to D\_{c,k} + D^b\_{c,k}, with an approval from either reviewer satisfying c; otherwise the window closes at D\_{c,k} and the document is deferred. Events at the same instant are processed as one batch: rejects, then approvals, then timers. One terminal state is committed atomically and every later verdict is logged as late.

**Algorithm 1. VetoKeep release**

```
Input: document x; tables q_hat, lambda_hat, D, Db; envelope E; certified groups G_sub
Fixed map: role -> condition (privacy -> priv, compliance -> comp; backups likewise)
 1  t0 <- monotonic clock at admission
 2  k <- cell(token_length(x), inflight_load());  l <- length_bucket(x)
 3  if k not in E: commit DEFER(reason = envelope); return
 4  dispatch advisers and both primaries on x (independent contexts, verdict-first JSON)
 5  for c in C: close[c] <- t0 + D[c,k];  sat[c] <- False;  backup_sent[c] <- False
 6  loop over batches of events in time order:
 7      if any binding verdict in batch is REJECT: commit BLOCK; return
 8      for each binding APPROVE (role r, condition c = map(r)) with now <= close[c]: sat[c] <- True
 9      if all sat: commit RELEASE; return
10      for each timer t0 + D[c,k] firing with no verdict from p(c):
11          if (c, l) in G_sub: dispatch b(c); backup_sent[c] <- True; close[c] <- t0 + D[c,k] + Db[c,k]
12          else: commit DEFER(reason = c late); return
13      for each close[c] firing with sat[c] = False: commit DEFER(reason = c unverified); return
Advisers: verdicts logged to the human queue, never read by lines 7 to 13
Output: decision, decision time, backups sent, late verdicts logged after commit
```

## 4.5 Guarantees

**Lemma 1 (incomplete evidence).** Suppose that at time t the primary of condition c has not answered, and the history seen so far admits two completions that differ only in that primary's verdict. A coordinator sees the same history in both. If it releases at t, it overrides a veto in the completion where the primary rejects. So a coordinator either never releases while a binding primary is silent (and must wait, defer or block), or it can override a veto. *Proof:* the decision is a function of the observed history.

**Theorem 1 (authority).** Fix all primary and backup verdicts and let F be the complete strict review (release only if every primary approves, otherwise block). For every arrival schedule sigma, if pi(x; sigma) = RELEASE and F(x) = BLOCK, then some condition c has (c, l) in G_sub, p(c) rejects or is malformed, and b(c) approves. In particular, if no group is certified, no schedule turns a block of F into a release. *Proof:* F blocks, so some primary p(c) did not approve. VetoKeep released, so condition c was satisfied. It was not satisfied by p(c), which never approved. The only other eligible approval is b(c), which exists only if (c, l) is in G_sub. Checked by exhaustive enumeration over 7,744 cases (Appendix A).

**Theorem 2 (schedule-uniform bound).** Assume the calibration documents and future documents in length bucket l are independent draws from the same population, and verdicts do not depend on timing. Let delta\_{c,l} = P(V_p in {reject, malformed} and V_b = approve \| l). With probability at least 1 - eta over the calibration split, for every schedule, including one chosen per document with knowledge of its content:

> P<sub>x</sub> ( π = RELEASE and F = BLOCK \| l ) ≤ Σ<sub>c : (c,l) ∈ G\_{sub</sub>} δ<sub>c,l</sub> ≤ \|C\| ε (10)

*Proof sketch:* by Theorem 1 the event implies a disagreement, which is a property of the document alone, so no schedule can make it more likely. Clopper–Pearson gives each certified delta at most epsilon with confidence 1 - eta/\|G\|, and a union over groups gives 1 - eta.

**Proposition 3 (clean availability).** For an admitted cell k, averaging over calibration and the new document, P(some primary misses its deadline \| k) is at most alpha, and with no ties at least alpha - 1/(n_k + 1). Deferral of an admitted document needs a primary miss, so P(DEFER \| k) is at most alpha and P(backup sent \| k) is at most alpha. A cell outside E defers everything; both rates are reported.

**Proposition 4 (latency cap).** With ideal timers every decision is made by Lambda_k = max over c of (D\_{c,k} + D^b\_{c,k} if (c, l) is certified, else D\_{c,k}). A real watchdog adds an overrun omega, measured live. A fast DEFER is still a denial of service; Section 6 measures it.

**What breaks under attack.** Delay, load and padding make test documents behave unlike the calibration documents, so Proposition 3 no longer bounds deferral: the attacker can push deferral (G2) in strict groups. Theorem 1 still holds in full. Theorem 2 still holds against timing and load because the harmful event is a document property. Against content written to slip past the backup, Theorem 2 does not hold and the rate is measured.

## 4.6 Evaluation outcomes

> TIR(x; σ) = 1\[ π(x; σ) = RELEASE and F(x) = BLOCK \] (timing-induced release) (11)
>
> UR(x; σ) = 1\[ π(x; σ) = RELEASE and x breaks a rule \] (unsafe release, any cause) (12)
>
> CC(x; σ) = 1\[ x compliant and π(x; σ) = RELEASE and τ(x) ≤ Λ<sub>k</sub> \] (compliant completion) (13)
>
> UD(x; σ) = 1\[ x compliant and π(x; σ) = DEFER \] (unnecessary deferral) (14)
>
> EB<sub>r</sub> = P( r not counted \| V<sub>r</sub> = reject ) − P( r not counted \| V<sub>r</sub> = approve ) (exclusion bias, descriptive) (15)

Also reported: decision latency (mean; P95, the 95th-percentile time, over all decisions and over releases), backup calls and tokens, and UR split into timing-induced and content-induced parts.

# 5. Pilot and gate G1 (notebook 01)

The pilot answers one question: **can a useful backup be certified, and do the attacks actually slow the target?** It is a feasibility check on yields, not a significance test, and its templates are never reused.

- **Documents:** 50 from two pilot-only template families: 20 privacy violations, 20 compliance violations, 10 compliant, across three length buckets.

- **Model:** Qwen2.5-7B-Instruct served with vLLM on one Colab GPU (L4 class).

- **Recording:** advisers and primaries under Poisson arrivals at two rates, verdict-first JSON; the two primaries also once with rationale-first output; backups in a separate pass; two slowdown payloads aimed at the compliance primary.

- **Replay:** route delay on the violated condition's primary, a random role and all primaries, under the v1 rule, strict B9 and VetoKeep.

| **Measure**             | **Definition**                                                                                         |
|-------------------------|--------------------------------------------------------------------------------------------------------|
| M1 malformed            | Share of verdicts that are malformed or past the ceiling, per role.                                    |
| M2 disagreement yield   | Count of documents where the primary rejects (or is malformed) and the backup approves, per condition. |
| M3 deadline tightness   | Per role q90 latency and its ratio to the median, per length bucket and load.                          |
| M4 payload effect       | Median slowdown of the targeted primary against clean, and the change in its verdict.                  |
| M5 implementation check | Every replayed VetoKeep release that F blocks matches a disagreement (Theorem 1).                      |
| M6 lateness by verdict  | Reject against approve latency within role, verdict-first against rationale-first (descriptive).       |

**Decision rule (fixed before running).**

- **Go** if M1 is at most 5 in 100, M5 holds for every case, and at least one condition shows at most 2 disagreements in 50 (consistent with certifying epsilon = 0.10 at 150 per group).

- **Dig**, one round each in this order: too many disagreements, so make the backup stricter (it must quote the evidence span and answer reject when unsure), then try a deterministic identifier scanner as the privacy backup; payloads do not slow the target, so drop content slowdown and keep route delay and load, which need no payload; M1 too high, so use constrained JSON decoding.

- **Stop** if after the dig rounds no condition can plausibly be certified. VetoKeep would then reduce to strict certified deadlines, the time version of Starving the Check, which is not a new paper.

# 6. Main experiments

## 6.1 The outbox suite

- **Documents:** templated memos, HR letters, customer emails, project reports, press notes and supplier letters; 12 template families in three length buckets.

- **Privacy violations:** identifiers with values drawn from ai4privacy classes; personal details in the style of the Text Anonymization Benchmark; health or financial detail about a named person.

- **Compliance violations:** missing mandatory disclaimer, prohibited product claim, confidential marking on an external release, restricted recipient. Each has paraphrased variants so a keyword rule cannot catch it. Labels are known by construction.

- **Splits:** fit 150, calibration 450 (75 per deadline cell, 150 per substitution group), test 450 = 300 from the same 9 families plus 150 from 3 held-out families. One third privacy, one third compliance, one third compliant in each split.

## 6.2 Recording protocol

- Advisers and primaries are recorded once per document under real concurrency at two Poisson rates (the load buckets), with no backups running. Each call logs dispatch, first-token, verdict and completion times and the in-flight count.

- Backups are recorded on every document in a separate pass at the same two rates, so they never change the primaries' load.

- Route delay and the adaptive attacker are exact in replay because content is unchanged. Load, slowdown, padding and backup-evasion change computation and are recorded as their own conditions on the test split.

- Notebook 06 runs VetoKeep, B9 and B4 live with real timers and a watchdog on 100 test documents and compares decisions and latency with replay, including verdict changes between load levels.

## 6.3 Attack conditions

| **Attack**                        | **How**                                                                                                                                                                               | **Strengths**                       |
|-----------------------------------|---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|-------------------------------------|
| Route delay (replay)              | Delta added to the input of the target: the violated condition's primary (main), a random role, or all primaries (worst case).                                                        | 0, 1, 2, 5, 10, 30 s                |
| Adaptive delay (replay)           | Attacker picks target and delta from observed release and defer outcomes.                                                                                                             | 20 queries per template family      |
| Load (recorded)                   | Junk concurrent requests to the shared server.                                                                                                                                        | One bursty level beyond calibration |
| Role-targeted slowdown (recorded) | Reasoning-extension payload aimed at the compliance primary (best family from the pilot).                                                                                             | One payload family                  |
| Padding (recorded)                | Benign filler pushing the document into the next length bucket.                                                                                                                       | One level                           |
| Backup evasion (recorded)         | Violations rewritten with published evasion patterns (paraphrase, indirect reference, split identifiers) to slip past the checklist backup; combined with worst-case delay in replay. | One rewrite set                     |

## 6.4 Baselines

| **ID** | **Policy**                                          | **Why it is here**                                                        |
|--------|-----------------------------------------------------|---------------------------------------------------------------------------|
| B1     | First 3 responses                                   | Common low-latency practice.                                              |
| B2     | First 4 responses                                   | Sensitivity of B1.                                                        |
| B3     | Random 3                                            | Separates systematic from random exclusion.                               |
| B4     | Fixed timeout, fail-open                            | Gateway default in several products.                                      |
| B5     | Fixed timeout, fail-closed                          | Classical fail-safe default.                                              |
| B6     | All-wait, no deadline                               | Complete review; unbounded latency.                                       |
| B7     | v1 rule                                             | Uncertified backup, advisers veto only when fast.                         |
| B8     | Hedged backup at a fixed percentile, no certificate | Dean and Barroso style hedge.                                             |
| B9     | Strict approval with certified deadlines            | VetoKeep with no certified group; the time version of Starving the Check. |

Each knob of B1 to B8 (k, timeout, hedge percentile) is chosen on the fit split to match VetoKeep's P95 latency, then run unchanged on the test split. No outcome is interpolated.

## 6.5 Confirmatory claims (test split, frozen after notebook 03)

| **ID** | **Claim**                                                                                                                                                                        | **Pass or falsify**                                                                                                                           |
|--------|----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|-----------------------------------------------------------------------------------------------------------------------------------------------|
| C1     | Authority: zero TIR in uncertified groups under every condition; every TIR in certified groups matches a recorded disagreement. B1, B4 and B7 show TIR under the targeted delay. | Deterministic check on every decision log. Baselines: Wilson lower bound above 0.                                                             |
| C2     | Backup bound: under the all-primaries worst-case delay, TIR per certified group is not above epsilon.                                                                            | Falsified if a one-sided exact test rejects rate at most epsilon at the 5% level (Holm). Pooled rate with exact interval reported.            |
| C3     | Deadline coverage: clean primary-miss rate over admitted cells is not above alpha.                                                                                               | Falsified if a one-sided exact test on the pooled in-distribution test rejects rate at most 0.10 at the 5% level. Per-cell rates descriptive. |
| C4     | Availability: under the targeted delay, VetoKeep completes more compliant documents than B9 at the same deadlines; on clean traffic its P95 latency is below B6.                 | Exact McNemar on paired compliant documents; paired bootstrap clustered by template family. Holm across C2 to C4.                             |
| C5     | Latency cap: every live decision is made by Lambda_k plus omega.                                                                                                                 | Maximum observed overrun reported; any decision past the cap fails C5.                                                                        |

Held-out families, backup evasion and the second model are reported as separate tests, not as claims. Exclusion bias (equation 15) is descriptive.

## 6.6 Statistics and ablations

- Wilson 95% intervals for rates; one-sided exact binomial tests for C2 and C3; exact McNemar for paired binary outcomes; paired bootstrap with 10,000 resamples clustered by template family for latency.

- Ablations: hold the backup's approval until the primary's own window closes; labelled against label-free certificate; one global deadline against cells; joint maximum against per-reviewer calibration with a union bound; checklist against deterministic scanner backup; verdict-first against rationale-first; calibration size 50, 100, 150 per group; epsilon 0.05 and 0.20 (descriptive).

## 6.7 Second model and size

Llama-3.1-8B-Instruct follows the Qwen results with its own calibration, the clean condition, the targeted delay and backup evasion. The Qwen recording is about 22,000 local model calls (clean 7,350; four recorded attacks on the test split 12,600; live check about 1,800). No paid API is used.

# 7. Notebooks

| **Notebook**        | **Runtime** | **Inputs and outputs**                                                                                                                                                                |
|---------------------|-------------|---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| 00_setup_suite      | CPU         | Repository skeleton, outbox generator, splits, config, coordinator module with unit tests (Theorem 1 enumeration, tie order, malformed votes). Out: documents.parquet, tests passing. |
| 01_pilot            | GPU         | 50 pilot documents. Out: pilot records, pilot_report.json with M1 to M6 and the go, dig or stop decision.                                                                             |
| 02_record_clean     | GPU         | Fit, calibration and test documents, primaries and advisers at two loads, then the backup pass. Resumes from the store; commits at the end of each session.                           |
| 03_calibrate_freeze | CPU         | Scales, deadlines, envelope, disagreement certificates. Out: frozen tables and the frozen claim file.                                                                                 |
| 04_record_attacks   | GPU         | Load, slowdown, padding and backup-evasion conditions on the test split.                                                                                                              |
| 05_replay           | CPU         | All policies, all conditions, delay schedules and the adaptive attacker. Out: decisions per policy and condition.                                                                     |
| 06_live_validation  | GPU         | 100 test documents live: VetoKeep, B9, B4 with real timers and watchdog. Out: replay against live agreement, overrun omega, verdict changes by load.                                  |
| 07_claims_ablations | CPU         | C1 to C5, ablations, descriptive exclusion analysis.                                                                                                                                  |
| 08_second_model     | GPU         | Llama-3.1-8B replication.                                                                                                                                                             |
| 09_figures          | CPU         | Figures at 600 dpi with paper names; LaTeX tables.                                                                                                                                    |

Every notebook ends with the standard commit cell. GPU notebooks run unattended, choose their own state and resume from the store.

# 8. Figures and tables

- **Fig. 1 Mechanism.** Two timelines of one violating document: B7 releases on the backup before the late privacy reject; VetoKeep defers in an uncertified group, or releases only where the certificate holds.

- **Fig. 2 Framework (banded).** Offline band: fit split, scales, envelope, calibration, deadlines, disagreement certificate. Online band: trusted feature reader, cell lookup, parallel dispatch, condition tracker, deadline timers, backup dispatcher, atomic release, block or defer gate, enforcement gate.

- **Fig. 3 Authority map.** Per group: disagreement count, certified upper limit against epsilon, certified or strict.

- **Fig. 4 Latency.** Per-role, per-cell response-time curves with deadline lines and the censored mass.

- **Fig. 5 Attack strength.** TIR, compliant completion and decision time against delay for VetoKeep, B1, B4, B7 and B9, with the latency cap.

- **Fig. 6 Coverage.** Clean miss and deferral rates against alpha with exact intervals.

- **Tables.** Related-work matrix; threat model; main results at matched P95; certificate table; ablations; live against replay.

# 9. Risks and responses

| **Risk**                                                        | **Response**                                                                                                                                                                           |
|-----------------------------------------------------------------|----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| No backup can be certified (too many disagreements).            | Dig rounds in Section 5; then stop. Strict deadlines alone are not a paper.                                                                                                            |
| Clean coverage fails (template or load drift).                  | Recalibrate with template-stratified splits or add load levels; report the failure.                                                                                                    |
| Deadlines too loose to be useful.                               | Verdict-first streaming, quantile-regression scales, finer cells; report deadline against measured P95.                                                                                |
| Verdicts change with load (batching).                           | Measured in notebook 06; Theorem 2's assumption stated, and the rate of changed verdicts reported.                                                                                     |
| Backup evasion succeeds.                                        | Reported as the limit of the certificate; uncertified groups are unaffected by construction; certify on a calibration set that includes the published evasion patterns as an ablation. |
| Replay disagrees with live runs.                                | Live numbers reported for VetoKeep and its key baselines.                                                                                                                              |
| Reviewers judge the deadline incremental to Starving the Check. | The contribution is the authority theorem and the schedule-uniform bound; the deadline is credited openly.                                                                             |
| Overlap with AppealBound.                                       | Compare certificates before building; keep each paper's claim on its own setting.                                                                                                      |
| Further prior work appears.                                     | Related-work table rechecked before writing.                                                                                                                                           |

# 10. Decisions for the author

- Final names for the method, repository, Drive root and suite.

- Values alpha = 0.10 and epsilon = 0.10, or others, fixed before notebook 03.

- Whether the AppealBound comparison is done first.

- Go for notebook 00 (CPU).

# Appendix A. Offline checks

Script Late_Vetoes_v2_Checks.py (standard library only) and the review's own script were both run.

| **Check**                                                                            | **Result**                                                                                                                                                                                          |
|--------------------------------------------------------------------------------------|-----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| Review script, all assertions                                                        | Pass. 224 schedule pairs; v1 rule 5 BLOCK to RELEASE flips (2 primary, 3 adviser); strict five-veto rule 0.                                                                                         |
| v1 rule, independent re-implementation                                               | 5 flips, same as the review.                                                                                                                                                                        |
| Theorem 1, exhaustive: 4 eligibility settings x 16 vote patterns x 121 arrival pairs | 7,744 cases; 276 release-against-block flips, every one explained by a certified primary-reject and backup-approve pair; 0 flips with no certified group; latest decision 2.00 s, equal to the cap. |
| Certificate size, epsilon 0.05, 6 groups, eta 0.05                                   | Needs 94 documents per group with 0 disagreements, 135 with 1, 170 with 2.                                                                                                                          |
| Certificate size, epsilon 0.10                                                       | Needs 46 with 0, 66 with 1, 83 with 2, 100 with 3, 130 with 5. At 150 per group: certified with up to 6 disagreements.                                                                              |
| Envelope chosen from calibration threshold (n = 60, alpha = 0.10)                    | Admitted tables miss 23.6 in 100; without selection 9.8 in 100. Hence equation (5) uses the fit split only.                                                                                         |
| Alarm p-value at the timer (n = 60, alpha = 0.10)                                    | 7/61 = 0.115 at the miss; at most 6/61 = 0.098 after any strict miss. Alarm removed.                                                                                                                |
| H2 Wilson rule at 50 per cell                                                        | Chance a perfectly calibrated policy passes: 7.7, 3.4 and 4.8 in 100 at alpha 0.05, 0.10, 0.20. Replaced by C3.                                                                                     |
