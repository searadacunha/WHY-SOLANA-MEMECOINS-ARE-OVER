# Pre-freeze software controls

Executed on 16 December 2026 with the existing Python 3.13 forensic runtime:

```sh
python -B research_validation/post_sniper_20261216/code/run_controls.py --report controls_final.json
```

`controls_final.json` is the final machine-readable output (34 functional tests,
nine scenarios, 180 synthetic trades). The earlier `controls.json` is retained
with its ledger row. The suite covers all eight
predicates, missing and stale quotes, exact atomic amounts, no partial failed
swaps, case sensitivity, future features/identities, historical reimports,
funding split contamination, explicit costs, simultaneous capital limits,
inventory retained after failed/missing exits and the historical portfolio.
It also verifies that the estimator counter observes the legacy nested
validation function. Actual data are refused by the prototype.

Nine end-to-end controls exercise 20 synthetic late-buyer trades for each of
three fixed seeds and three price effects (0, 0.1, 0.5). Null controls lose their
explicit costs; medium/strong controls have positive numerical returns. Every
control retains NO_EDGE_VALIDATED. These are execution accounting controls,
**not a power test of a terminal inferential pipeline**. That pipeline and the
raw-feature adapter are not implemented. No real result was read for these controls.

The planning calculation in the historical output is a normal approximation
for a future independent 16-test study. It is not empirical power and is not
this historical registry's multiplicity threshold.
