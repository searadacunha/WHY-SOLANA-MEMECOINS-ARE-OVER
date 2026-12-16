# Independent pre-freeze review, 16 December 2026

Scope: historical exploratory diagnostic and a synthetic-only paper contract.
No new real outcomes were calculated before these reviews. Reviewers were
read-only and did not execute study scripts. The first legacy execution reviewer
inherited context containing historical results; that first review is **not blind**.
The protocol, leakage and statistics reviews used fresh contexts with results,
derived outputs, tables, controls and registry outcome rows prohibited.

The original review found material faults. They were fixed before this freeze:

- historical reimports cannot become future trades; manifest status, period,
  collection time and coverage are checked;
- feature windows cannot finish after their availability; minute/hour rules
  check the specified anchors; incomplete history remains missing;
- nominations relate members, launch groups and funding components; selection
  as well as development overlap is rejected for B;
- every paid entry/failed-exit fee enters cash and realized PnL once; positions
  without exits retain inventory and budget consumption;
- anchor/buyer/event/component identifiers and incomplete wallet-sale follow-up
  survive in outputs;
- the historical portfolio reserves fees, breaks admission ties by alert/mint,
  and distinguishes last alert, price snapshot end and last simulated exit;
- the historical registry counts nested validation, paired/subgroup estimators
  and rate calculations, conservatively including repeated displays/searches;
  no global cluster count is mislabeled as effective independent sample size.

The statistics reviewer independently rechecked the previously reported causal,
cash and coverage issues and identified the extra fee-accounting and comparison
counting corrections. The final protocol review passed the limited scope.
The statistics review's initial FAIL remains part of the review history; its
resolution is recorded in the final follow-up, not erased by claiming all initial
checks passed.

Final statistics follow-up: **PASS in this limited scope**, zero real comparisons
before computation, effective independent sample size unknown. The detailed
counter includes repeated estimator/display calls and is deliberately conservative.

Remaining gates are explicit and hard: no audited raw-feature adapter, exhaustive
reference-trade history, nominee selection, funding network census, actual landing
distribution, matching or terminal inference. **Real paper manifests are refused.**
None of these audits establishes readiness for real prospective analysis, an edge,
or ownership of a source-defined group. Synthetic tests validate accounting only.
