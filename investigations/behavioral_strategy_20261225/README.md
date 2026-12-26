# Behavioral investigation — liquidation priority (2026-12-25)

**Status: NO_EDGE_VALIDATED.** Historical exploratory analysis, independently replayed on 2026-12-26. No live execution, RPC collection, inference of common ownership or change to the running detector.

## Findings

- The CnzMAuz7 funding network has seven observed alerts with the same majority recipient (GrZG7tR3). Five have detailed sale coverage. In all five, that recipient sells first, 88–125 seconds before the first other tracked seller. Two of the five tokens double within five minutes even though the same liquidation structure is present.
- A pre-alert majority-recipient rule appears on 569 of 1,657 alerts. Of 29 with complete recipient-set coverage, 26 have the first observed sale after the alert. The predicted address sells first in 24/26 (16/18 development and 8/8 later validation). The latter eight belong to two retrospective groups only.
- Of 32 observed five-minute doublings in the selected exit-wallet sample, 31 have an observed sale at least one second before the first sampled doubling. In 27 the tracked native SOL deltas already exceed the recorded initial purchase tickets. This is not a consolidated profit ledger, and sampled prices can miss earlier crossings.
- A historical 1 SOL, 60-second follow-up simulation yields +0.31% net on 291 complete development observations and −3.13% on 244 complete validation observations. A day-block bootstrap yields a descriptive 95% interval of −7.94% to +0.91% on the latter. No executable quotes or prospective validation.

The data supports a hypothesis of staggered distribution of inventory. It cannot establish discretionary human intent, public-buyer independence, common control or the cause of the price trajectory. The exact rule is already contradicted by two observations. The wider profitability hypothesis remains unvalidated.

Read the full [French report](REPORT.fr.md). The [group results](derived/groups.csv), [launch-level signal](derived/signal.csv), [priority diagnostics](derived/priority.csv), [secondary test](derived/tests.csv), and [transaction excerpts](derived/evidence/) are available with full addresses and signatures. The original source tables live elsewhere in this repository; the full generated transaction tables are reproduced by the code, avoiding a second copy of the large archive.

## Reproduction

Run from the root of this repository, with the frozen source files unchanged. The publication pins the main commit and the registry branch commit in [inputs.json](inputs.json). The registry is used only for retrospective overlap, never for the rule. Obtain the pinned registry commit if it is missing locally.

```bash
git fetch origin 782d08328665310ae143f33ef570261433accc0b
python -m pip install -r investigations/behavioral_strategy_20261225/requirements.txt
python investigations/behavioral_strategy_20261225/audit.py --output /tmp/solana-behavioral-replay > /tmp/solana-behavioral-bootstrap.txt
mv /tmp/solana-behavioral-bootstrap.txt /tmp/solana-behavioral-replay/bootstrap.txt
python investigations/behavioral_strategy_20261225/verify.py /tmp/solana-behavioral-replay
```

The verifier checks the eleven generated output digests and key numerical conclusions. Exact numeric formatting and byte equality were tested with the pinned Python dependencies on Python 3.12. Inputs are hash-checked before processing. The branch and PR lists document the historical inventory only. All analyses are exploratory and apply to the selected archived data. No live trading or automated action is authorized by the code.
