# Post-sniper followability: no edge validated

**NO_EDGE_VALIDATED.** The historical 15-minute rule loses after estimated costs.
The 5-minute rule has a positive complete-case mean, but loses that sign when
the dominant historical group or best day is removed. Neither result validates
a prospective rule. A precisely nominated observation set may still be tested
under experiment A; these data do not establish generalization B.

This is a new exploratory diagnostic of already examined data, computed on
16 December 2026. Historical estimates and planning counts come from
[history.json](derived/history.json),
whose `source_manifest`, `code_sha`, `config_sha256`, `period` and comparison
accounting support reproduction. The original studies and PR #27 are unchanged.

## Historical results obtained in this run

The replay first reproduced the published 12 signals, then corrected USD features
and sizing to the previous completed SOL hourly close, following PR #27. It
assumes that close is available immediately at the next hour; publication latency
was not measured. Net return is SOL proceeds minus SOL principal and estimated
costs, divided by principal before fees. The $500 size is converted to SOL using
the previous completed hourly SOL/USD close at the alert timestamp, held fixed
through the trade.
The panel contains 1,657 detector-selected alerts. Its old TEST contains 642
alerts from 15 September 2026 10:46:05 UTC to 29 September 10:47:58 UTC; price
collection ends at 29 September 11:23 UTC. This is not a census of launches,
and the earlier TRAIN/VALIDATION/TEST names do not make any part newly independent.

| Diagnostic | 5-minute rule `R_2x@5m` | 15-minute ridge `L_2x@15m` |
|---|---:|---:|
| Selected alerts | 39 | 179 |
| Complete simulated trades | 38 | 164 |
| Censored / no entry quote | 1 / 0 | 13 / 2 |
| Historical groups / UTC days among selected alerts | 7 / 9 | 40 / 12 |
| Mean net, complete trades | +4.46% | −23.74% |
| Median net, complete trades | +43.43% | −98.89% |
| Probability of loss, complete trades | 15/38 (39.47%) | 91/164 (55.49%) |
| Worst net trade | −99.73% | −100.00% rounded |
| Mean of worst 5% of complete trades | −99.59% | −99.87% |
| Pointwise group-bootstrap interval for mean | [−40.23%, +17.32%] | [−35.87%, −12.35%] |
| Pointwise day-bootstrap interval for mean | [−11.40%, +15.14%] | [−37.17%, −10.17%] |
| Without best token | +2.50%, n=37 | −24.36%, n=163 |
| Without best day | −0.76%, n=30 | −27.27%, n=146 |
| Without largest historical group | −22.77%, n=13 | −24.04%, n=122 |

The largest historical group accounts for 25/38 complete 5-minute trades
(65.79%). Its identifier is a shared-ticket configuration,
`k:21.13+21.08+19.77+19.34`; it is not proof of one operator or a causal wallet
identity. The exact per-group and per-day metrics are in each diagnostic's
`summary.by_group` / `summary.by_day`. Those grouping labels cannot be
retroactively used as signals. Effective independent sample size is unknown;
the group/day counts above are not an estimate of it.

The 15-minute rule again selects 76 doublings out of 165 observed price windows;
its later-entry trading sample has 164 complete trades. A doubling of the alert
spot price is therefore not a follower's net profit. All 90 execution-sensitivity
cell means from the PR #27 replay remain negative. Those cells use estimated
reserves: 45 use target-touch exits and 45 use the following sampled price.
Neither constitutes contemporaneous size-specific execution quotes.

## Missing data and constrained historical portfolio

The auxiliary cash diagnostic starts with 5,000 notional dollars, trades 500, reserves fixed
entry/exit fees and allows at most ten positions. Admission uses only the entry
quote, not future coverage. Censored entered positions retain capital through
the end. These remain hypothetical trades on spot-price series and estimated K.
Every dollar figure below is **notional, using the previous completed hourly
SOL/USD close at the alert timestamp, held fixed through the trade**;
the model does not convert SOL proceeds using the exit exchange rate. It is not
a realized USD portfolio. Settled equity values unresolved principal at 500 while
deducting its paid entry fees; the separate zero-value sensitivity removes it.

| Cash diagnostic | 5-minute | 15-minute |
|---|---:|---:|
| Entered / settled | 39 / 38 | 36 / 34 |
| Budget rejections / missing entry opportunities | 0 / 0 | 141 / 2 |
| Exposed positions at end | 1 | 2 |
| Settled PnL, including paid entry fees | +$847.31 | −$3,600.38 |
| Cash at end | $5,347.31 | $399.62 |
| PnL if exposed tokens are worth zero, with exit fee reserve | +$346.71 | −$4,601.37 |
| Drawdown of settled equity | 29.66% | 72.01% |

The zero-value row is a sensitivity, not a realized loss. Intra-position
mark-to-market drawdown, real fill capacity, actual failed-transaction costs and
the wider launch universe are not identifiable. Missing entry quotes do not
prove an impossible trade. The complete-case means omit these uncertainties.

For the capped 15-minute exit, assigning every omitted alert the full +100%
profit with no fees still gives at most −13.37% over all 179 selections. For
the 5-minute rule, assigning the single missing case −100% gives +1.78% over
39 alerts, before unknown failure fees; assigning it +100% gives +6.91%.
These are arithmetic sensitivities, not population confidence bounds.

## Prospective A and B

[candidate_A.json](candidate_A.json) nominates the 17 exact case-sensitive
addresses of session 3's `ansem_deployer_network`, selected at
2026-12-16T14:16:41.871917Z. The registry became available at 14:10:56Z.
It is a documented observation set, with common control **not established**.
Its nomination is independent of this diagnostic's return ranking. It is not
the ticket-configuration group driving the historical 5-minute mean.

Activation is **not started**: test dates are null, observed prospective trades
are zero, and no wallet qualifies yet as a causally selected late buyer. Session
3's archives cover selected transactions from 19 April to 1 November 2026;
they do not establish current dormancy or a complete universe. An empty recent
window is not evidence of inactivity. Reimport time is never backdated first_seen.

The [registered plan](analysis_plan.md) separates A, one preselected group, from
B, time-separated and disconnected funding networks. It fixes eight hypotheses,
including the owner's late-buyer question, 0.1 SOL paper size, 1 SOL per-rule
budget, five positions, observable alert plus five seconds minimum delay,
30-second entry expiry, full atomic fills and a 15-minute timeout. A future
real adapter must validate these measurements, not merely assert complete flags.

The late-buyer prototype now preserves the buyer and anchor, evaluates the
remaining return after its observable purchase, and distinguishes its subsequent
sales before our entry and during our position. Missing follow-up is unknown.
The corrected entry point is `code/paper_followup_v2.py`; the frozen v1 remains
for provenance. **Both refuse real paper manifests.** There is no live strategy,
executable-quote backtest or persistent paper service demonstrated here.

## Rule dispositions

| Rule / family | Disposition and exact scope |
|---|---|
| Historical 15-minute ridge | Rejected as an economic candidate under the evaluated historical model; not a universal proof of no possible edge. |
| Historical 5-minute rule | Exploratory lead, promising only to test on genuinely future operations after causal group nomination. It fails the +5% useful-mean target and robustness gates here. No claim for B. |
| Fresh funding; dormant return | Candidate hypotheses to test; no performance estimated because causal complete histories are unavailable. |
| External demand; retained inventory; migration liquidity; dispersed flow | Candidate hypotheses to test; no contemporaneous normalized features/size-specific execution panel available. |
| Group repetition | Candidate hypothesis to test; exhaustive settled reference histories are missing. |
| Late buyer after first snipe / own entry | Candidate hypothesis to test; no pre-nominated eligible wallet or private own-entry record supplied. No wallet-arrival edge measured. |

No rule is validated. “Candidate” does not mean empirical support. The A
nomination alone is not evidence of future profitability, and dependence on one
group would not refute A if its next operations genuinely validated the fixed rule.

## Multiplicity, precision and verification boundary

The instrumented analysis records **1,491,671 conservative comparison/estimator
invocations**, including three deterministic searches, 16,710 legacy validation
calls and repeated displays. Claims review found two additional real-data
regression replays in the test suite, initially omitted from the ledger. The
[additive accounting record](audit/REGRESSION_REPLAYS.md) conservatively charges
each the full analysis count as an upper bound. This first subtotal is 4,475,013.
[CI accounting](audit/CI_ACCOUNTING.md) also charges a bounded family of up to
16 repeated CI jobs, including unused slots for final delivery verification,
at the same per-job upper bound. The [official ledger total](audit/registry_final.log)
is therefore **28,341,749**. This includes unconsumed verification slots and is
not a count of tests already performed, distinct tests or independent tests.
All analytical results are exploratory; no
historical significance claim is made. The official threshold is obtained from
`registre.py compter`, not from a nominal 16-test denominator.
The total retains the two local regression replays conservatively charged above.
CI repetitions add no independent economic evidence, but are still charged.
The attempted CI exclusion was rejected on review and removed. Actual jobs
must be checked against the 16-job envelope before delivery; excess executions
or analytical changes require additional accounting.

A future separately registered independent family of 16 tests, useful mean +5%,
SD 1.0 and one-sided precision of five percentage points requires approximately
2,991 independent units for precision and 5,116 for 80% power against +5%, under
a normal approximation without a design effect. Fat tails, common days and
funding networks can require more. These are planning values, not empirical
power. There is no sequential peeking procedure; the planned test has one fixed
terminal look and a fixed 90-day duration after activation, even if underpowered.

Functional checks: [the final research-suite log](audit/test_research_final.log)
records 57 tests and 14 subtests passed. The study's 39 tests are included.
[Nine null/medium/strong synthetic controls](controles/controls_final.json)
(180 trades) verified accounting and
never promoted an edge. Matching, nominee selection, raw-feature derivation and
terminal inferential gates remain unimplemented; real data are hard-blocked.

The post-calculation additive fixes are recorded in the root
[amendment 001](../../amendements/001-2026-12-16-followup-window.md) and
[amendment 002](../../amendements/002-2026-12-16-external-witness.md).
They change neither the historical analysis nor its output. The original shared
registry utility still tolerates witness I/O errors; the added strict verifier
must pass after each append. Its latest result is in
[witness_final.json](audit/witness_final.json). Persistent
automatic integrity monitoring is not claimed.

[Delivery verification](audit/DELIVERY_VERIFICATION.md) records the commands,
failures and reproduction boundary. The first reproduction attempt matched one
fresh copy but failed its overall original-tree check during concurrent report
writing. A clean two-copy retry is blocked by the required disk floor pending
space or explicit authorization; two successful reproductions are not claimed.

## Deviations and data notes

- The referenced separate “audit of 16 December” could not yet be located in the
  accessible repository or handoff paths; PR #27 and session 3's current files
  were read directly. No supposed finding from the unavailable audit is invented.
- Initial inspection found only an unfinished observatory draft. Final PR review
  located the delivered cache-only collector in PR #30. Its original snapshot
  and raw source hashes were verified. Seventeen bounded history requests for A
  were submitted to that shared queue; a bounded cache-only cycle returned all
  17 as `WAITING_CACHE` and exit 2 (`PARTIAL`), with no new observations. The
  [receipt](collector_receipt.json) preserves code, source hashes and coverage.
  The snapshot retains 37 older transactions, no executable quote panel and
  unknown original collection times. The live shared-budget migration remains
  incomplete. No competing collector, RPC counter or paid service was created.
- Historical original collection time is 29 September; today's import/replay is
  not historical observation. Membership available today is only usable forward.
- The first `gel.py ajouter` attempt named amendments under the study directory,
  but the new files were at repository root. It failed without changing the lock;
  the existing files were then referenced by their correct relative paths.
- Additional artifacts after this report provide the final reproducibility,
  audit and collector-readiness checks. No uncompleted check is implied here.
- Claims review found and registered the two full-suite regression replays
  described above. No output, historical row or frozen method was rewritten.
