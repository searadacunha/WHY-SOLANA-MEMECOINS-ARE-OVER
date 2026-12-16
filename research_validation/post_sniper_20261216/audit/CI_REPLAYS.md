# Automated regression replays and first CI failure

Additive verification note, 16 December 2026 14:57 UTC. No frozen analysis,
reference result, statistical count already recorded or test assertion changed.

At head `0a074e9e233bd27b8d5e078eac224ccf7f4dc0cd`, the existing generic CI ran
the same pre-existing regression assertions in isolated GitHub copies:

| Event / workflow | Python 3.12 job | Python 3.13 job |
|---|---:|---:|
| [push 49824969840](https://github.com/searadacunha/WHY-SOLANA-MEMECOINS-ARE-OVER/actions/runs/49824969840) | 153517322133 | 153517322722 |
| [pull_request 49825020443](https://github.com/searadacunha/WHY-SOLANA-MEMECOINS-ARE-OVER/actions/runs/49825020443) | 153517501191 | 153517500375 |

GitHub step metadata was checked for all four jobs. Dependency checks, strict
legacy-artifact reproduction, README claims, unit tests and mypy succeeded.
All four jobs then **failed** lint on the two inherited BLE001 handlers in the
unchanged frozen `code/registre.py`. Their final secret/publication step was
**skipped**, not passed. The separate publication-guard job and local scanner
passed; they do not erase those four CI failures.

The fix copies the already documented local lint exception into `ruff.toml`,
restricted to that exact registry file. No other rule or path is exempted. The
strict external-witness verifier remains required after each ledger append.
The exact whole-repository CI Ruff command then passed locally. This is not a
repair of the upstream utility's optional-witness behavior.

## Registry classification

The first version proposed excluding immutable-reference CI replays as
reproduction. Independent claims review rejected that exception under this
study's stricter frozen counting convention. The exception is withdrawn.
`CI_ACCOUNTING.md` registers all analytical CI invocations within a conservative
16-job envelope, explicitly distinguishing observed jobs and unused slots.
The two local pytest replays already charged are retained without subtraction.

The fixed `test_frozen_panel_replay` calls the same PR #27 replay and asserts
previously published numerical results. These automatic executions add no new
economic evidence or independent observations, but they still consume the
registered comparison envelope. Every retry executing analysis consumes a slot.
More than 16 jobs, changed analytical code or changed expected references require
new accounting. Failures remain recorded; expectations must not be changed to
hide a divergence. The new conservative total is 28,341,749, including unused
reserved slots, not a count of already performed or independent tests.

SHA-256 identities, unchanged from the tested head:

| File, relative to repository root | SHA-256 |
|---|---|
| `research_validation/test_closed_hour_replay.py` (including fixed expectations) | `0d466985e5f74f2c6eb080e378891eeedb94e697a8c8993a5a98386fadba0c74` |
| `research_validation/closed_hour_replay.py` | `aad4cfd216d96f9c17c23b77355805467a1e6d985c2448efff5d762564fa1713` |
| `research_validation/post_sniper_20261216/code/ana_history.py` | `f2d4c0cea8fd71189f933860f4a5b085b5def0fdca9ed1545045bae2548994e5` |
| `research_validation/post_sniper_20261216/derived/history.json` | `b7d150ddb63fe5cd160d09dc205b8d4bbdd26135dce1e063475915bdeb7457eb` |

Input identities are in `PROTOCOL.lock` and `history.json.source_manifest`.
The generic CI pytest command is recorded verbatim in `.github/workflows/ci.yml`.
Later CI results remain available on PR #31. These checks do **not** fully
reproduce this study's `history.json` in two fresh copies. That separate local
requirement remains `BLOCKED_DISK` pending an observed successful retry.
