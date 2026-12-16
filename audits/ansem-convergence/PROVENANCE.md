# Provenance and reuse

Run `ansem-convergence-20261216`, schema 1. Code commit:
`a3daf8b40c122be254b5aa5b49bd0da321b89e5b`.

The executable fixture, source request hashes, coverage and output hashes are
listed in [inputs.json](inputs.json), [execution.json](results/execution.json),
and [artifact_manifest.json](results/artifact_manifest.json). The fixture's
`sources` array contains each original cache file's hash, exact request and
selected transaction IDs. Original collection times are null. Archive read:
16 December 2026 14:13:02 UTC. Final replay: 14:25:33 UTC.

## Exact source revisions

| Source | Revision | Use |
|---|---|---|
| `main` inspected | `b35c4dc20ca83ff0dd8faf2e8bd19fb2c784d59f` | Destination and publication policy |
| PR #28 | `2469815b52c27fe6e97e6f9d14350b8add99d87f` | Parent branch; existing signature and bridge verification |
| `ansem-network` | `0fe9f55cbf742d5f7f5af027145471c628824332` | Historical reports, amendments, raw key transactions and public posts |
| `forensics_v2/decode.py` Git blob | `4756a5d93904340f2ef44890d61741a8a8660d71` | Instruction decoding, owner balances and residuals |
| `audits/ansem-signatures/verify.py` Git blob | `7b37a184572884eb467de788a77d76c2dc757879` | Ed25519 validation, strict JSON and pinned inputs |

The archived public posts are checked against the exact author's identifier,
expanded wallet link and ID-derived timestamp. Their collection times and raw
response hashes remain in `results/historical_cases.json`. Original X and
FxTwitter live requests were unsuccessful; mirrors were not substituted as new
primary evidence. The source Git commit remains required to replay those cases.

## Licenses and changes

At PR #28's exact revision, root `LICENSE` (blob
`e54059f986c3aaafcd67b22c8e375236ed54064f`) explicitly covers `code/` under MIT.
The new script keeps Benjamin Da Cunha's copyright and MIT identifier. Root
`LICENSE-CONTENT.md` is blob `a5b82a95ca6abe0f82b13c3601ee586bc9c97ce3`.
The repository's separate content notices are preserved.

The license wording does not explicitly settle source outside `code/`. The two
existing modules above are used in place on behalf of the repository owner,
unchanged. No external copy or newly asserted license for them is introduced.
Cryptography 51.0.1 is reused from the installed runtime; installed metadata
declares `Apache-2.0 OR BSD-3-Clause` and has SHA-256
`ded529ae70bd0d96088af3745376f28a814adf41f465b5ec89d482dc112eed00`.
Its notices stay in the installation. Pytest 9.2.0 and Ruff are existing test
tools. No installation script, paid service or new dependency was installed.

The additional code validates trust boundaries that the historical decoder
otherwise defaults, writes an instruction ledger, selects documented paths and
calculates conservative bounds. It reuses 847 existing lines across the two
modules instead of copying them. The measured result is 1,380 validated cached
transactions, 6,585 decoded transfers and 40 selected graph edges using zero
new RPC attempts; no speedup or predictive-performance claim is made.

## Publication boundary

Only public on-chain fixture data and the supplemental findings are published.
Private work directories and regenerated full ledgers are ignored by Git.
No endpoint URLs, credentials or personal exports are included. Historical files
and studies are unchanged. The PR depends on #28; it is not authorization to
merge either PR or start a collector. The collection request is prepared but
not submitted, with zero authorized attempts until the shared collector and
global budget are verified.

## CI relocation note

The original execution at `a3daf8b` remains reproducible from that commit. The
current entry point is `audits/ansem-convergence/replay.py`, relocated after CI
identified `code/` as the legacy stdlib-only measurement boundary. Its MIT SPDX
identifier and copyright remain explicit. No existing decoder/verifier is
changed. `results/integration_verification.json` records the relocated code SHA,
tests and fresh byte-for-byte output comparisons. Original result manifests are
preserved. Two CI workflows declare the already-used cryptography version and
the audit workflow runs the replay against all six committed expected hashes.
