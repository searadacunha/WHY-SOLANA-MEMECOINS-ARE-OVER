# Independent audit record

Two separate `claims-auditor` agents reviewed the conclusions on 16 December 2026,
read-only, without network and without seeing one another's findings. Both returned
**PASS** for this descriptive exploratory inventory after editorial corrections.

| Criterion | Reviewer A | Reviewer B |
|---|---|---|
| Source-to-number traceability | PASS | PASS |
| Denominators | PASS | PASS |
| Effective independent n explicitly unknown | PASS | PASS |
| No hidden new statistical testing identified | PASS, descriptive scope | PASS, descriptive scope |
| No unresolved p cited | PASS | PASS |
| Exploratory versus confirmatory | PASS | PASS |
| Power and matched-control limits | PASS | PASS |
| Claims remain within available evidence | PASS | PASS |
| Deviations and data notes | PASS after editorial addition | PASS after editorial addition |
| Numeric and reporting consistency | PASS | PASS |

Each independently checked the 30 manifest entries against Git, nine output
hashes, two repeated-output directories, 255 wallet windows, group sizes, the
34+2 launch count, BY4 1000/977 and its sampled balance, graph counts and 10/14
service crossings. They read actual verification command stdout from
`verification_runs.json`. Neither re-ran the study pipeline.

Their required editorial corrections were: explicitly state independent sample
size as unknown; consolidate post-inspection changes in a final deviations
section; retain the bounded Jito source excerpt. Reviewer A recorded the report
hash `1e3f6d27ddccdcfa6ec4d0a1bdb35e2844467c312cc732f3dbf6c0941f1e43e0`.
Subsequent editorial changes clarify that historical R3 applies to the nine
walked wallets, not the eight unwalked leads, and capitalize one sentence.

Separate blind code reviews and fixes are described in `VERIFICATION.md`. This is
not a completed confirmatory frozen-study audit. Neither claims reviewer verified
live RPC authenticity, cryptographic signatures, private data or Jito online.
Agreement with archived bytes does not establish current activity, personal
identity, common control or profitable execution.
