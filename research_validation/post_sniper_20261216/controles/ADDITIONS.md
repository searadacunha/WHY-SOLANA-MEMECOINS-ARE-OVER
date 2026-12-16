# Additive controls, 16 December 2026

After the two blind-review findings, without editing frozen files:

```sh
python -B -m pytest -q research_validation/post_sniper_20261216
python -B research_validation/post_sniper_20261216/code/verify_witness.py
```

Observed: **39 tests passed, 14 subtests passed**. Five new tests cover the
post-buy/pre-entry sale, unknown follow-up coverage, exact witness head, stale
witness and malformed witness. Existing full synthetic execution controls remain
in `controls_final.json`; the additions change only sale diagnostics and the
read-only integrity gate, not entries, exits, returns or selection.

The strict live witness check returned `EXACT_EXTERNAL_WITNESS_VERIFIED`, three
ledger rows at this instant. Its new control-ledger row will require another
strict check. No real paper input is accepted by either paper entry point.
