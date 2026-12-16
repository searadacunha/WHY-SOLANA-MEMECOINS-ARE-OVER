# Do closed-hour SOL quotes change the post-detection result?

**The 15-minute ridge model still selects launches that double more often in the historical TEST. Its simulated trade still loses money.** Within comparable cluster-days, an additional permutation check finds 56 hits against 56.77 expected under the null. The data do not establish that the model can pick the better launch within a given group on a given day.

This is a retrospective sensitivity analysis of the public [post-detection study](../post_detection_edge/README.md). TEST has already informed several studies. An independent confirmation would require new alerts and a strategy fixed in advance.

## Reproduce offline

Run from the repository root with Python 3.12 or 3.13. The first command uses only the standard library and prints JSON for all 12 signals. The second requires pytest and includes one end-to-end replay. Generated locks and intermediate tables are confined to a temporary directory.

```bash
python3 -B research_validation/closed_hour_replay.py
python3 -B -m pytest -q research_validation/test_closed_hour_replay.py
```

[Replay code](closed_hour_replay.py) · [Regression tests](test_closed_hour_replay.py) · [Original lock](../post_detection_edge/tables/LOCK.json) · [Original TEST results](../post_detection_edge/derived/final_test_summary.json)

## What changes

The [frozen hourly file](../post_detection_edge/data/sol_usd_hourly.json) stores each SOL/USDT close under the **start** of its UTC hour. Both the [original feature builder](../post_detection_edge/code/build_10_dataset.py) and [trade sizing](../post_detection_edge/code/trade.py) use the close of the hour containing the alert. That close can be nearly an hour in the future. The [later timing audit](../post_detection_forensics/temporal_leakage_audit.md) already identified the issue. The 15-minute ridge also uses this information through `log10_mc_usd`.

The replay prices an alert at time *t* with the close keyed by `(floor(t / 3600) - 1) * 3600`. It rejects missing and invalid quotes. This assumes the prior close is available as the hour turns. SOL/USDT is the study's proxy for SOL/USD.

1. Check dataset hashes, price-series hash, hourly-file hash, unique mints and chronological splits. Replay the original search and require matching TEST membership, search budget, counts, Holm p-values, net means and verdicts before evaluating the correction.
2. Rebuild `mc_usd` and `log10_mc_usd` and use the same completed-hour convention for position sizing. Keep the 325 TRAIN, 690 VALIDATION and 642 TEST alerts. The development search uses TRAIN and VALIDATION only. It reads a hash of TEST to identify the panel.
3. Repeat the published [signal search](../post_detection_edge/code/an_40_signals.py) for the same three horizons and use the original decision and cost rules. The replay holds the earlier choice of horizons fixed. The original univariate discovery stage is outside its scope.

The quote changes **1,646 of 1,657** market caps. The search evaluates 482,508 candidate rules versus 482,519 originally and fits 18 models in each run. The selected one-hour rule changes membership on **102 of 642** TEST alerts. Its spot hit count moves from 27/76 to 25/60 and both versions fail the original statistical gate. This is a change in model selection. Neither chosen one-hour rule uses USD directly. The JSON includes both predicates under `headline_rules`.

## Price classification and trade simulation

The original and corrected versions each have one statistical survivor among 12 signals under the study's criteria and zero economic survivors. The table follows that same 15-minute ridge model family. The target is a doubling from the alert spot quote within 900 seconds, on 606 TEST windows meeting the original coverage criterion. The separate trading simulation uses a later entry.

| TEST measure | Original | Completed-hour replay |
|---|---:|---:|
| All observed spot windows | 188/606 (31.02%) | 188/606 (31.02%) |
| Selected | 75/164 (45.73%) | 76/165 (46.06%) |
| Remaining | 113/442 (25.57%) | 112/441 (25.40%) |
| Selected minus remaining, percentage points | +20.17 | +20.66 |
| 95% cluster bootstrap interval, points | [10.66, 30.33] | [11.06, 30.34] |
| False positives / observed negatives | 89/418 (21.29%) | 89/418 (21.29%) |
| False negatives / observed positives | 113/188 (60.11%) | 112/188 (59.57%) |
| One-sided Fisher p after Holm over 12 | 0.00002692 | 0.00001474 |
| Simulated trades with complete windows | 163 | 164 |
| Mean gross return | −9.81% | −10.36% |
| Mean net return | −23.28% | −23.74% |
| 95% cluster bootstrap interval for mean net | [−35.87%, −12.04%] | [−35.87%, −12.35%] |

The corrected classifier flags 179 TEST alerts before coverage filters. The simulation includes 164, with 13 censored and 2 lacking an entry quote. It takes the first recorded spot quote between 10 and 20 seconds after the alert, targets 2× and times out at 15 minutes. Costs assume $500 per trade, 1% per leg, 0.005 SOL per transaction and constant-product impact from estimated reserves. An optimistic target fill, unknown depth, outages and omitted failed transactions limit execution claims. These returns are simulated. The false-positive and false-negative rates refer only to the price target. They say nothing about fraud or wallet ownership.

## Does the lift persist within groups?

The pooled Fisher test treats alerts as independent. The published 95% intervals resample complete inferred clusters 2,000 times with seed 20260929. This addresses some dependence while leaving differences in the mix of groups and days in the pooled contrast.

We also condition on the **published cluster × UTC alert day**. A cluster connects launches through overlapping sniper wallets, creators or ticket configurations across the full snapshot. These retrospective links are used for inference only. They do not prove common control.

Within each block, keep the numbers of selections and hits fixed. Under exchangeable labels the number of selected hits follows a hypergeometric distribution. The script convolves the integer counts across blocks and computes the exact one-sided upper tail. Blocks with constant selection or constant outcome add the same count in every permutation. Only blocks where both vary contribute to the comparison. The blocked p-values receive a separate Holm correction over the same 12 signals.

| 15-minute ridge | Original | Completed-hour replay |
|---|---:|---:|
| Informative blocks | 33 | 33 |
| Alerts contributing to conditional comparison | 246 | 246 |
| Selected hits in these blocks | 55 | 56 |
| Expected under conditional null | 56.38 | 56.77 |
| Exact upper-tail p | 0.7039 | 0.6401 |
| Holm p for conditional test | 1 | 1 |

The conditional analysis has less support and asks a narrower question. Serial dependence can still violate exchangeability. The result is consistent with differences in the mix of groups or days contributing to the pooled lift. It cannot establish the cause or exclude smaller within-group effects.

A separate descriptive check removes TEST alerts sharing an observed creator or sniper address with either role in development. Of 602 retained alerts, 571 have an observed spot window. The model selects 75/164 hits versus 95/407 elsewhere, with a simulated net mean of −23.27% across 163 trades. Address turnover, missing development keys and shared infrastructure preclude a claim of independent operators. The ANSEM launch predates this panel, which cannot establish its execution or attribution.

## Can execution assumptions or missing trades reverse the loss?

The same replay prints the entire `execution_15m_ridge` grid. Cross the original five entry delays, three position sizes ($100, $500, $1,000), three multipliers on the constant-product K (0.5, 1, 2) and two exit rules. All 90 simulated net means are negative. The 72 cells with positive latency range from −41.18% to −7.67%. The least negative one uses the next quote after a target hit, $100, five seconds and twice the baseline K. Its pointwise 95% cluster interval is [−24.67%, +5.83%]. This is a retrospective extreme, with no simultaneous confidence guarantee. No new rule was fitted.

These rows use the original $500 and K. The first two numeric columns allow eligibility to vary with entry time. “Touch” caps an observed target exit at 2×. “Next” sells at the following recorded price and can receive more or less. Neither models an actual order book.

| Minimum delay | Touch net | Next net | Touch net on the same 164 mints | Paired change vs 0 s, pp (95% interval) |
|---|---:|---:|---:|---:|
| 0 s | −21.32% | −12.57% | −20.85% | Reference |
| 5 s | −21.83% | −17.50% | −21.83% | −0.98 [−5.66, +6.11] |
| 10 s | −23.74% | −18.65% | −23.74% | −2.89 [−7.64, +4.30] |
| 15 s | −25.38% | −21.27% | −24.93% | −4.08 [−8.48, +2.19] |
| 20 s | −27.38% | −25.34% | −26.95% | −6.10 [−10.12, +0.13] |

Paired differences resample clusters of mints with a complete simulated touch exit at every delay. Eligibility is determined retrospectively. The intervals include zero. The apparent decline does not establish a causal delay effect. Zero latency assumes access to the alert price itself and serves only as a diagnostic.

**Optimistic bound for capped exits.** Keep each observed net return and assign every omitted alert the maximum gross profit (+100%), with no costs. The primary mean across 179 alerts is then at most (164 × −23.73884% + 15 × 100%) / 179 = **−13.37%**. The highest such bound among the 45 touch cells is −3.41%. This is arithmetic on this panel under an exit cap, not a population confidence limit. It does not apply to the unbounded next-quote rule, a different execution path for observed trades or another cohort.
