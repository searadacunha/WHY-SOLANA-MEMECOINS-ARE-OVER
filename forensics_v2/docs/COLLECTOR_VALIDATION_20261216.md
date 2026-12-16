# Mission 1 validation — 2026-12-16

Code exercised: `4d6e64a8c4b28a73d2e81b4b93a4ebbac35c709c` (clean working tree). Public main inspected:
`b35c4dc20ca83ff0dd8faf2e8bd19fb2c784d59f`. UTC clock, local paths and GitHub
administrator access were verified in this session.

## Integration and checks actually run

- PR #26: open draft, `36b0941cbc04e8bfb48d5ad7826772a9500e72ec`; reused as the branch base.
- PR #29: open draft, `dbdd2faffdce5d0ce5bb3c291b5012d1fb083d81`; merged locally into validation, not into main.
- PR #27: open draft, `4686709751db666562bf4e20186219b668761ecf`.
- PR #28: open draft, `2469815b52c27fe6e97e6f9d14350b8add99d87f`.
- `git merge-tree --write-tree HEAD <head>` reported no textual conflict for #27
  and #28. Their studies were not merged or recalculated by this mission.
- Baseline RPC suite: **27 passed** on the locally verified main checkout.
- PR #26 RPC suite: **56 passed** on the validation branch.
- General suite after this change: **277 passed, 2 skipped**. The two skips require
  the missing private trade table and private ledger; they are not successes.
- Existing SAR offline suites: **15 runtime, 12 parallel, 18 research tests passed**,
  each in its temporary state. No production mission or email was created.
- Ruff, `code/run_all.py --deps`, publication guard (37 protected README files)
  and the secret/publication check passed. Strict historical artifact replay and
  the separate Dark MAGA test trees were not rerun locally in this mission.

Reproduction commands are in `COLLECTOR.md`. The general pytest command also used
`--ignore=forensics_v2/private_trades` to exclude private source-inspection copies.
The publication checks were run on the committed code above. Later documentation
commits do not change the exercised implementation.

## Before / after, with denominators

| Check | Main before | Validated implementation |
|---|---:|---:|
| Valid synthetic two-page histories accepted | 20/20 | 20/20 |
| Duplicate-page histories wrongly accepted as complete | 20/20 | 0/20 |
| Concurrent reservation, eight spawned processes, 200 requested credits | Not rerun on main | Exactly 100 admitted at ceiling 100 |
| Shared request queue / immutable source-hashed snapshot | Absent from inspected main | 36/36 cached requests committed; 37 distinct transactions |

The synthetic comparison is a regression probe, not a prevalence estimate for
historical corruption. The same 20 valid and 20 duplicated histories were supplied
to the exact baseline RPC module and the candidate. Existing PR #26 supplies the
integrity correction; this mission does not claim it as a new independent fix.

## Bounded cycle on real existing caches

The private run selected the first 32 matching transaction requests and first two
root full-history requests in sorted cache filenames, with a scan cap of 2,000
files. Selection was for infrastructure validation, not a representative chain
sample. The queue also generated two continuation pages. Three invocations with
limits 16, 18 and 8 jobs closed and reopened the state between invocations.

- Result: **36/36 requests DONE**, **37/37 distinct bodies normalized**, no
  contradictory signature in this sample. Source hashes were rechecked on all
  **36/36 original cache files**, unchanged.
- A separate verifier re-read raw responses and compared signature, slot,
  blockTime, fee, execution status and availability time on **37/37 rows**.
  This is an implementation check, not independent RPC or cryptographic evidence.
- Observed slots: **295819456–450971972**. Observed timestamp envelope:
  **2024-10-15T20:16:12+00:00** through **2026-09-27T10:37:17+00:00**.
  These are extrema of a sparse cache sample, not continuous coverage.
- Original collection timestamps are unknown. Import completed on
  **2026-12-16T14:26:28.341222+00:00**. `history_complete=false` remains explicit.
- Measured worker/snapshot durations in this single run: **29.4 ms, 37.8 ms,
  12.8 ms**. Process peak RSS: **55508992 bytes**. State after the
  run: **575884 bytes**. These are one-run measurements, not an SLA.
- Collection cost: **0 network attempts, 0 credits**. Existing file counter
  stayed **139222**. Network entry points were blocked in the cycle harness.

Final run ID: `m1-20261216T142628Z-010259be`. Final manifest SHA-256:
`d7aabeb22e1ef8081e20aa87e914a7c1d9dd3ae4bf4c396d8bb17de374322313`. Private input selection, exact reproduction
script, run results, independent checks and test XML remain in the mission's
ignored private directory. Raw source objects and snapshots remain in the shared
private collector state; no wallet list or personal transaction export is committed.

## Observed service state and remaining work

The historical disk-backed WSMO path is a broken link while PHI-Data is unmounted.
The accessible source clone and SAR runtime were located on the internal disk.
SAR remained running and idle, with zero RPC today, the same source hashes and
no restart. Its last completed production cycle was 186 on December 11; this
mission did not create a new SAR cycle. Its 5 GiB historical disk threshold also
remains unchanged; any future collector transport must use the 13.5 GB floor.

The new collector is **stopped after the bounded cache cycle**. No scheduled next
execution or background operation is claimed. The host-wide RPC gate is disabled.
The live blocker is the unreconciled SAR attempt ledger versus weighted credits
and the missing SAR-to-collector transport/admission adapter, followed by draining
and migrating all old lock users. The exact rollout is in `COLLECTOR.md`.

External comparisons, exact commits and licenses are in
`COLLECTOR_PROVENANCE.json`. No dependency was added and no third-party code was
copied. No live RPC, financial order, production deployment, PR merge, historical
study modification or analytical signal validation was performed.
