# Review and verification record

This is an exploratory descriptive add-on, not certification of a newly frozen
study or a statistical ownership test. Earlier studies remain unchanged.

Code executed: `a3daf8b40c122be254b5aa5b49bd0da321b89e5b`.
Report audited by two independent claims reviewers: SHA-256
`f4abe6b8d4a40daa066d0d331223dda80b927d87fc66607dd60cf9642b2434b7`.
Neither claims reviewer read the other's report or modified study files.
Both performed independent offline calculations outside the study directory.

## Code review corrections

- Missing error fields, missing CPI lists, duplicate instruction groups,
  inconsistent token ownership, malformed indexes/balances and conflicting
  transaction captures now fail explicitly. Failed transactions emit no transfer.
- Instruction events are used instead of net-derived counterparty edges. Owner,
  transfer authority, fee payer and signer remain separate fields.
- Net owner gain cannot substitute for gross proceeds in an upper bound. The
  final code matches the named sell and token/WSOL legs in one outer-instruction
  group, then the unwrap. Net gain is a diagnostic. Tests cover a gross 100/net
  19 receipt followed by payment 80, and reject a gift plus unrelated deposit.
- The protocol reviewer gave a targeted PASS after that correction, requiring
  the wording “same outer-instruction group” rather than exact nested CPI
  ancestry. The final code uses that narrower wording. No claim is made that
  this partial history supplies a complete flow-allocation model.

## Claims review

| Criterion | Reviewer: numbers | Reviewer: scope |
|---|---|---|
| Traceability to raw inputs and output | PASS | PASS |
| Denominators | PASS | PASS |
| Independent controllers / effective sample size | PASS: explicitly unknown | PASS: explicitly unknown |
| Multiple comparisons | PASS for descriptive scope; no inferential claim | PASS for descriptive scope; no inferential claim |
| Unresolved p values | PASS: none used | PASS: none used |
| Exploratory labels | PASS | PASS |
| Power | PASS: explicitly unknown for common control | PASS: explicitly unknown for common control |
| Scope of conclusions | PASS | PASS |
| Deviations and data notes | PASS | PASS |
| Presentation and exact arithmetic | PASS | PASS |

The numbers reviewer independently reconciled 40 graph edges, the focused CSV,
seven sales, both bounds, both July payments and the historical signature set.
The scope reviewer independently reconciled all 6,585 transfer events against
the raw fixture and checked the historical amendment and coverage statements.
Both checked the six deterministic output hashes against the two fresh replays.

Claims-review corrections were applied before final PASS: control commonality
is **not established**; absent holder signature does not exclude prior consent;
the effective sample size is unknown; historical sources and post-hoc changes
are explicitly identified. No calculation changed during claims review.

## Executed checks

`results/verification.json` records actual commands, exit codes, runtime,
timestamps and output hashes. The 116 tests passed with zero skipped. Ruff
passed on the two new Python files. PR #28's signature and bridge scripts ran
successfully. Two fresh archives of the committed files, with separate HOME
directories and no network, reproduced all six deterministic artifacts exactly;
source input hashes remained unchanged (`results/reproducibility.json`).

An initial incompatible local Python/CFFI combination and an initial test run
without the archive variable were not treated as final successes. Existing
cached dependencies and the pinned archive were used for the successful run.
No package was installed and no shared runtime was changed.

The publication guard is run against the exact final commit after committing
the evidence and report. This check and the repository secret scan are separate
from evidence validation; neither authenticates RPC finality or human identity.
No remaining review finding justifies a common-controller attribution. Missing
history, mint-extension state, finality and collector budget remain open.

## CI integration review

Initial remote CI at `cfafa0f` rejected the audit's location under `code/` because
that directory is reserved for legacy stdlib-only measurements. At `97201f2`,
the replay moved to `audits/ansem-convergence/replay.py`; only its root-depth
calculation changed. The test import and two CI workflows were updated. The
dependency checker itself and all original modules remain unchanged.

Both independent claims reviewers rechecked the exact relocation diff and
`results/integration_verification.json`, and maintained PASS on all ten criteria.
They independently confirmed that undoing the root-depth change restores the
original replay hash, and that both new fresh runs produce exactly the six
original artifact hashes. The 116 tests again passed with zero skipped; the
dependency check and repository-wide Ruff also passed locally.

Current report SHA-256, independently checked by both reviewers:
`ab4491027611059941b662b0f60292c991e7055be0c2aa3291583ac76e4d7c20`.
Only the license/runtime wording, command and relocation note changed in the
report. No figure, denominator, selection rule, bound or verdict changed.
