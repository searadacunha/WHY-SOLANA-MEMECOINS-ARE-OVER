# Observable post-sniper behaviour: registered development and prospective design

Run `post-sniper-20261216T135959Z`, schema `wsmo-post-sniper/1`.
Owner: Benjamin Da Cunha. Code base: PR #27, commit
`4686709751db666562bf4e20186219b668761ecf`. Registration is the timestamp and
hash in the new PROTOCOL.lock, not the timestamp of this draft. Historical
studies, freezes and outputs remain unchanged. Simulation and read-only research
only; no signed orders, submissions, extra paid services or independent RPC client.

## Questions and distinct populations

**A:** can following a particular group selected before its next launches earn
a positive net return? A result dependent on that group can support A only.
**B:** does a frozen rule generalize to previously unseen groups and connected
funding networks? Holding out wallets alone is insufficient.

Explicit owner question: *Can we recognize a wallet that buys after my entry or
the first snipe, whose arrival repeatedly precedes a rise still exploitable?*
The alert is the time that purchase and its required group/wallet attribution
actually become observable to the consumer, not its block timestamp. Entry is
later still. Measure the follower's remaining return, not the wallet's snipe gain;
record the wallet's subsequent sales before our exit and their observable timing.
The `first_snipe` and `own_entry` anchors are separately labelled. An own-entry
analysis requires a private, timestamped entry record; none is assumed available.

## Historical diagnostic (exploration only)

Rerun PR #27, including its baseline validation and closed-hour repricing. Add
descriptive per-cluster, per-day, token and portfolio diagnostics for exactly
`R_2x@5m` and `L_2x@15m`, using the corrected selected rules and published
$500 / 10-second / touch-exit assumptions. Reuse existing code without changing
its assumptions. Enumerate all selected alerts and all missing entries/censored
windows. For each rule publish mean/median net, loss fraction, worst return and
5% expected shortfall, counts of mints/groups/days, concentration, and removal
of best token, best day and largest group. Pointwise bootstrap intervals by
published cluster and UTC day are diagnostics, not confirmatory inference.
Published clusters are retrospective, not causal signal features or ownership.

Publish an auxiliary $5,000 cash portfolio, $500 per position, ten positions,
ordered by alert then case-sensitive mint. Admission occurs at the first known
entry quote; release at observed exit. Reserve censored entries until panel end,
mark them at zero only in a clearly labelled loss sensitivity. Missing entries
are non-identifiable opportunities, not confirmed missed fills. No mark-to-market
drawdown can be inferred between recorded exits. Report settled-equity drawdown
and conservative unresolved-position value separately. There is no capacity
claim from the historical estimated K. No new historical signal search beyond
repeating the existing search; all its counts and diagnostics go into the ledger.

Historical period is exhausted for independent testing. Reimporting it today
does not manufacture historical first_seen. PR #27's comparison budgets are
preserved; this run logs its full replay and diagnostic family, including
repeated deterministic searches. No historical p-value validates this mission.

## Small prospective family, fixed before outcomes

Eight simple hypotheses, applied separately to A and B (16 primary tests).
Each is a standalone rule, not a grid or a combination search. Same execution
and exit for every rule. The thresholds are engineering choices, not estimates
of optimal values. Absent measurement means UNIDENTIFIABLE, never false/zero.

**Registry boundary:** this current study's official threshold includes every
real historical comparison recorded here, including repeated searches. It is
not 0.05/16, and no significance or validation is claimed from it. The 16-test
power calculation below is a design calculation for a separately registered,
strictly future confirmatory study, with its own immutable inputs and ledger.
That future study must freeze its complete family before collecting its test.
If prospective analysis instead stays in this ledger, use the larger total from
`registre.py compter` for both correction and power; 16 is then insufficient.

| Rule | Fixed trigger / measurement available by decision |
|---|---|
| fresh_funding | At least two wallets first funded in the preceding hour by a known group; each has a verified empty pre-funding history, excluding service-funded links. |
| dormant_return | Group purchase after at least seven fully covered days without observed activity; an incomplete history cannot establish dormancy. |
| external_demand | In the completed 60 seconds following snipe, at least five distinct external buyers and net external inflow at least 1 SOL. Membership known then. |
| inventory_retained | Group liquidated no more than 50% of acquired inventory by the end of that minute, accounting for transfers and balances. |
| migration_liquidity | Migration confirmed and at least 100 SOL of measured executable pool reserve at decision. Virtual reserves are not interchangeable with actual spendable reserves. |
| dispersed_flow | Completed 60-second buy HHI <= 0.25, sell HHI <= 0.50 and largest exit-recipient share <= 0.50; missing/zero total flow is unidentifiable. |
| group_repeat | Last five fully settled earlier launches of this same group under the reference policy (buy each group launch with the same size/delay/exit): >= 3 positive and median net > 0. Outcomes must be available before decision. |
| late_buyer | First observable buy by a pre-nominated wallet strictly after anchor and within 300 seconds, attribution and buy both observed by alert. One alert per mint/rule. |

All observations carry event_at, available_at, complete, evidence hashes and
measurement window start/end. No variable with window_end or available_at later
than alert may be used. Group membership and funding components carry effective
and availability dates. SOL/USD uses only a completed hour with an archived
publication/observation timestamp before decision. Primary portfolio is in SOL,
so USD conversion is not needed for its decisions.

## Nomination, splits and exclusion of leakage

The session-3 group registry and collector snapshot must be immutable, hashed,
schema-versioned inputs. A is the 17-member source-defined `ansem_deployer_network`,
selected at the time in `candidate_A.json`, after the registry became available
at 2026-12-16T14:10:56Z. The exact case-sensitive members and source hashes are in
that file. This is an observation set, not an established common owner. Selection
does not depend on this mission's returns. Activation dates are deliberately null
until the prerequisites pass; a new additive, sealed activation fixes T0 before
any test trade. No substitution by a post-hoc best group is permitted.

Late-buyer nominees use only development data with causal identities and executable
quotes: at least ten completed distinct launches on five days, then choose at most
one wallet per group by the highest conservative net mean, ties by case-sensitive
address. Log *every* evaluated wallet (selection multiplicity), including failures.
With no eligible candidate, this rule remains pending. Freeze nominee addresses,
membership, connected funding components and source hashes before selection/test.
Past top performance selects a candidate, never validates it.

Prospective start T0 is the first UTC midnight at least 24h after all prerequisites
(collector, complete universe coverage, dated registry, sealed nomination,
measured latency and archived execution quotes) pass. A reserves its next
operations for a fixed 90-day test. B uses 14 days development, then a 24h purge,
14 days selection, a further 24h purge, then a fixed 90-day test. B development,
selection and test groups/funding components are disjoint; reject ambiguous links
from an independence claim. All groups on one mint form one launch unit. Shared
UTC market days are dependence blocks. Later-discovered cross-split links are
reported as contamination; historical identities are not silently backfilled.
Purge 24h also between historical outcomes used for nomination and the live test.

No monitoring of cumulative performance before the single terminal analysis.
Operational coverage, health, costs and counts may be checked, not returns.
Stop at the stated date even if underpowered: insufficient data gives indeterminate,
not an extension chosen after results. Any rule retouch uses a new preregistration
and new future data. All 16 rules, including null/absent signals, stay in the registry.

## Executable paper contract and risks

The consumer has no networking or signing capability. It reads snapshots and
amount-specific quotes archived by the one shared collector. No second collector,
worker, quota counter or RPC retry loop is created. Requests enter the verified
shared queue only; until that contract exists they are clearly pending requests.
Never migrate or reset old workers' credit counters. This mission's RPC budget is 0.

Each rule has an independent 1 SOL *hypothetical* portfolio, fixed size 0.1 SOL,
five simultaneous positions, at most one position per mint. Combined deployment
of 16 portfolios is not claimed. Order simultaneous alerts by (observable time,
case-sensitive mint, event ID); no return-ranked allocation. Schedule decision
at alert + 5 seconds; use the first amount-exact quote received after that time,
no later than alert + 30 seconds. Quote age <= 2 seconds. Recorded alert minus
event time plus quote receipt minus alert is the measured observation/decision
delay, not a claim about actual transaction landing. A separately measured landing
distribution remains a prerequisite to execution validation.

Atomic exact-in swap or no fill. No partial fills. Quotes already include route,
AMM fees and impact: never charge those twice. Apply a further conservative 100bp
slippage haircut; add archived network fees and applicable tips exactly once,
bounded at 0.001 SOL per leg by policy. A quote is a simulated opportunity, not
proof it would land. Use explicit failure/no-route outcomes with their actual
attempt costs when archived. Missing quote/price is UNIDENTIFIABLE, not a zero
profit, zero-cost failed swap or dropped row. Unknown costs invalidate valuation.

Timeout sale of the full simulated acquired quantity at entry + 900 seconds;
first matching quote received within 30 seconds, <=2s old, same conservative
haircut. No touch-at-high limit fill, stop, take-profit or retry optimization.
Exit failure or missing quote leaves the complete position exposed until a later
registered execution version exists. Capital remains locked. A conservative
sensitivity values exposed tokens at zero and reserves the maximum permitted
exit fee; this is a bound under the policy, not an observed realized loss.

## Evaluation, uncertainty and decision

Primary estimand: mean net per entered trade for each rule and scope. Publish
attempt/all-alert denominators too, including non-trades, missing data, zero-signal
days, dead tokens and failed launches. List universe inclusion and gaps; a sample
conditioned on an existing detector cannot stand for all launches.
Report mean, median, loss probability, portfolio cash/PnL, settled drawdown and
separate unresolved exposure, worst loss, 5% expected shortfall, frequency,
measured quote-size capacity and token/group/day concentration. Report performance
by nominated group; remove best token/day and dominant group. Removal of the A
group is outside A's estimand; for B it is an essential robustness check.

Matched controls are nonselected launches from the same group/day where possible,
same age (60-second bins), log liquidity (factor 2), trailing completed-minute
volatility (fixed terciles learned in development), and SOL regime (sign of previous
completed UTC-day return). Match without outcomes, nearest observable liquidity,
ties by mint, no replacement. Report unmatched count and avoid causal attribution.

Terminal inference: Bonferroni alpha 0.05/16 (or larger complete registered family
if added before results); lower one-sided block-bootstrap bounds separately over
launches/funding components and UTC days, 200,000 resamples, fixed seed 20261216.
Require both bounds above zero, point mean >= 5%, median >= 0, profitable conservative
portfolio, no single token/day reversing its net sign; for B also remove dominant
group and retain sign. Dependence across connected components and market days may
remain; neither bootstrap invents independent groups. A uses day/launch blocks
within its one group and makes no population-of-groups claim. The implemented
paper consumer does not auto-promote a result to validated: terminal inference,
matched controls and independent review remain a separate gated analysis.

Plan precision: simultaneous normal-approximation 5 percentage-point half-width,
SD 1.0, and 80% power against mean +5% under independent units. The code reports
the resulting required counts; these are planning approximations, not measured
power for fat-tailed clustered returns. Require >=30 distinct UTC days; B additionally
>=30 disjoint funding components. Raw trades are not independent units. Estimate
design effect in development before the final test and use the larger resulting
sample requirement; if unavailable or unmet, no validation. Synthetic null/medium/
strong controls must pass through the full implemented software and verify fail-closed
behaviour. They do not prove statistical power for a not-yet-implemented final test.

Rule dispositions: rejected in its tested scope, promising to test, or validated
in an explicit simulation scope. Pending/unidentifiable rules receive no invented
performance. Keep `NO_EDGE_VALIDATED` unless every preregistered gate passes.
No simulated validation establishes real execution. The present deliverable can
finish with a frozen design, historical diagnostics, tested consumer, and an
honest blocked prospective checkpoint if required data remain unavailable.

## Explicit implementation boundary before this freeze

The present executable `paper.py` is a **synthetic-only contract prototype**. It
rejects real manifests even if they claim complete coverage. This is deliberate:
there is no audited raw-to-feature adapter, exhaustive group-reference history,
funding-component census, nominee selection or measured landing distribution.
Eight threshold predicates are exercised, not eight raw-data extractors. Declared
hashes/complete flags do not prove their semantics. In particular, supplying five
past returns cannot prove they are the last five in a complete group history.

Enable real paper replay only in a new version added to the freeze after an
adapter and these gates are implemented and independently reviewed on synthetic
fixtures. Never edit this frozen file or grant a flag to bypass the gate. The
future terminal analysis must add matching, full uncertainty and all registered
decision criteria before any real test outcomes are opened. Operational snapshots
may then record alerts/orders without revealing cumulative returns.

Late-buyer uses one portfolio and one opportunity per mint. If both anchors exist,
the first observable alert wins; equal times use the fixed event-ID order. The
output preserves anchor and buyer and reports anchor-specific metrics. Own-entry
requires a private hashed entry artifact checked by the future adapter. Follow-up
sales are outcomes, never signal inputs; incomplete sales history yields unknown.
