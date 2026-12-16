# Executed verification

Local verification on 16 December 2026, Python **3.13.1**:
Actual command timestamps, exit codes and stdout are in
[verification_runs.json](verification_runs.json).

| Command/check | Observed result |
|---|---|
| `python -m pytest -q tests/test_group_registry.py` | **17 passed**, no skips |
| `python -m pytest -q -rs --ignore=investigations/dark-maga --ignore=investigations/dark-maga-archives --ignore=investigations/dark-maga-history/objects` | **236 passed, 2 skipped**; skipped private trades and private ledger integrity tests, unavailable on this machine |
| `python code/run_all.py --deps` | **PASS**, 67 modules under code; no undeclared third-party import there; optional figure dependency unchanged |
| `ruff check . --extend-exclude investigations/dark-maga,investigations/dark-maga-archives,investigations/dark-maga-history/objects` | **PASS** |
| `python forensics_v2/publication_guard.py --branch main --commit f1a4fcec91ff6034cc290d544e80836b18f1cda5` | **PASS**, 37 protected README files unchanged |
| `python code/check_no_secrets.py` | **PUBLISHABLE** on the analysis tree; existing deliberately published identifiers remain allowlisted |
| `python -m forensics_v2.investigations.group_registry --out NEW_EMPTY_DIRECTORY` | Three successful final-code replays: deliverable plus two fresh output directories; all **9/9 payload SHA-256** values identical |

The two reproduction runs used the same checkout and pinned Git objects, not two
independent data providers or fresh source clones. They establish deterministic
replay, not truth of the historical RPC responses. No cryptographic signature
verification was newly performed; that remains the separate scope of PR #28.

An initial run failed on optional metadata differences between duplicate archive
copies; it was not counted as success. The initial `code/` placement failed the
dependency checker because the reused forensic package lives outside `code/`.
The new module was moved beside existing forensic investigations; no checker or
historical file was weakened. Earlier lint failures were corrected before these
final checks. Earlier integration-test skips preceded output generation; the final
17-test registry run has none.

The full historical `--strict` replay was not run locally, because it rewrites
artifacts; any CI replay is a separate check on the submitted commit. Existing
Dark MAGA suites are outside this change and were not locally run.

## Independent reviews

Two blind, read-only code reviews were performed under `etude-gelee`:

- **silent-failure-hunter:** required execution status and instruction fields,
  nonempty archives and source counts, decoder residuals, Git/blob correspondence,
  and owner mentions absent from account keys. A second review left zero-net owner
  mentions open; the caller now reads both raw pre/post owner lists and a dedicated
  test covers this case. No historical decoder was changed.
- **leakage-auditor:** raw SPL accounts retained, owner snapshots explicitly limited,
  first availability separated from collection time, and service-stop flags exported.
  Its follow-up found no remaining major issue in those three items. It did not
  inspect outputs or attest the clock/replay execution independently.

These reviews are not a full frozen-study statistical audit. No confirmatory test,
significance threshold or performance verdict was produced; power and matched
controls are unavailable. Conclusions are separately reviewed against the outputs.
Both independent claims reviews returned PASS on all ten descriptive-report
criteria; see [AUDIT.md](AUDIT.md). A subsequent `--require-clean` publication check
correctly refused while the new verification log was still uncommitted; that run
is not a successful publication check.

## Queue supplement, after 15:17 UTC

The dated queue supplement adds no analytical code or changes to the nine
payloads. All nine payload SHA-256 values were checked unchanged, the receipt's
input hash matched the archived request, and the 52 queued IDs/subscriptions and
request windows were verified against the immutable shared snapshot. The registry
tests were rerun: **17 passed in 0.05s**, no skips. `git diff --check` passed.
See [COLLECTOR_SUBMISSION.md](COLLECTOR_SUBMISSION.md) for the executed bounded
cache-only cycle, verification assertions and the separate failed import attempt.
These supplemental checks were not included in the earlier independent audits.
