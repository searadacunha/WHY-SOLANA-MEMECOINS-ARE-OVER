# Delivery verification

Run `post-sniper-20261216T135959Z`, 16 December 2026 UTC. This file records
observed checks, including failures; it is not part of the frozen analysis.

| Check actually executed | Result |
|---|---|
| Shared Python 3.13 environment: `python -m pytest -q research_validation` | 57 passed, 14 subtests passed. Exact final log: `test_research_final.log`. Its historical replay and the earlier full-suite replay are accounted for in `REGRESSION_REPLAYS.md`. |
| Study fixtures, including additive v2/witness tests | 39 tests passed, with 14 pytest subtests. The final research-suite total includes these tests. |
| Exact added CI command: `python3 -B -m unittest discover -s research_validation/post_sniper_20261216 -p 'test_*.py'` | 39 tests passed, exit 0. Exact log: `unittest_final.log`. Synthetic fixtures only. |
| `code/run_controls.py --report controls_final.json`, before the freeze | 34 original functional tests and nine synthetic scenarios, 180 trades. Frozen report: `../controles/controls_final.json`. Subsequent five additive tests are separately documented. |
| Shared Ruff: `ruff check research_validation/post_sniper_20261216 --per-file-ignores '**/registre.py:BLE001'` | PASS. The exception is limited to the unchanged imported registry utility. |
| `git diff --check` | PASS before delivery commit. |
| Official `gel.py verifier` | 39 frozen files intact, one addition, ledger under known freezes. |
| `python3 -B code/verify_witness.py`, from the study directory | PASS, exact external witness and six ledger rows after CI accounting. No repair or rewriting performed. |
| Official `registre.py compter` | Initially 4,475,013; the additive CI envelope brings the conservative budget to 28,341,749, including unused slots. See `registry_final.log` and `CI_ACCOUNTING.md`. |
| `python3 forensics_v2/publication_guard.py --branch main --commit HEAD` at `f0bba074119318af92f227f48a705f771f06839c` | PASS, all 37 protected README files unchanged. |
| `python3 code/check_no_secrets.py --require-clean` at `f0bba074119318af92f227f48a705f771f06839c` | Exit 0, `VERDICT: PUBLISHABLE`. Full local log: `/tmp/post-sniper-secrets-final.log`; no private scanner input is published. |
| Two independent claims audits | PASS on all ten criteria after the recorded corrections; see `FINAL_REVIEW.md`. |

## Reproduction status

The first attempt used the official `repro.py` with two fresh copies, isolated
HOME, no ledger appends and `--commande 'python3 -B code/ana_history.py'
--sorties derived/history.json --fois 2`, under a 4 GB disk reservation.
Pass one reported `IDENTIQUE derived/history.json`. The overall command exited
1 when its original-tree integrity check found newly written report/handoff
files. The orchestrator was writing those files concurrently. Frozen inputs
remained intact, but this attempt is **not a successful two-copy reproduction**.

A clean retry was prepared after committing the report. The prerequisite
`diskguard.py check --need 4G` refused: 16.97 GB free, 4 GB requested, 13.50 GB
floor. The retry has not been launched without explicit permission or sufficient
space. No file was deleted, no reservation lowered and no check bypassed.
The final two-copy reproduction is therefore **BLOCKED_DISK**, unless a later
dated entry below records its actual completion.

## Other refusals and unavailable checks

The protocol guard rejected a batched inline command intended to produce a
separate registry-refresh artifact. The refusal is preserved verbatim in
`../registre/refus_garde.jsonl`. That write was abandoned; no alternate script
or path was used to perform it. The frozen A nomination still references its
original source snapshot. Supported read-only freeze and witness checks passed.

The initial observatory-path check missed the delivered PR #30 collector. Final
inspection verified its cache snapshot and sources, submitted 17 bounded A-history
requests and ran `python -B -m forensics_v2.collector run --max-jobs 17
--max-seconds 30` from its clean worktree at
`a579ce0b7069950fb414690c18d531fa236ce318`. Exit 2 correctly reports `PARTIAL`:
17 cache attempts, 17 `WAITING_CACHE`, zero new observations. The new snapshot
and raw sources were rehashed successfully; the old observations and source
manifest hashes are unchanged. `../collector_receipt.json` provides provenance.
No live data, real paper manifest, real pool reconstruction, measured landing delay,
matching/inference pipeline or persistent service was demonstrated. The separate
audit named by the task could not be located. These are open limits, not skipped
tests counted as successes. Collection cost for this session: zero RPC attempts,
zero RPC credits, no additional paid service.

## Remote CI follow-up

The first four generic CI jobs passed their regression and type-check stages
then failed lint; their final publication stage was skipped. The exact frozen
registry-file exception was added to `ruff.toml`, matching the documented local
check. The whole-repository CI Ruff command passed locally after that change.
See `CI_REPLAYS.md` for exact runs, job identifiers, source hashes and the
distinction between fixed automated reproductions and analytical experiments.
The initial proposed exclusion of CI replays was rejected on review and removed;
`CI_ACCOUNTING.md` now charges a conservative 16-job envelope. At head
`90beeea1af391439fc3bb02b4cfcdeb8d7b81353`, all seven GitHub checks passed.
The latest remote outcome and final consumed-slot count are recorded on PR #31;
no future success is assumed.
