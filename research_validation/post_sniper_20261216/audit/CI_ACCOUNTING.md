# Conservative CI comparison envelope

Recorded 16 December 2026 after eight generic CI jobs had executed the unchanged
historical regression. This is additive accounting, not an exemption or a change
to the frozen analytical method. An independent claims review rejected the first
proposed CI exemption. That exemption has been removed; all these invocations
are now charged using the same conservative bound as the two local replays.

The registered envelope contains **at most 16 jobs**, each charged the full
1,491,671-comparison upper bound justified in `REGRESSION_REPLAYS.md`. Each job's
one `closed_hour_replay.run()` is a strict subset of the larger instrumented
analysis. The eight remaining slots are not claimed as completed analyses.

| Slots | State when this record was written | CI run IDs and job IDs |
|---|---|---|
| 1-4 | Observed at `0a074e9e233bd27b8d5e078eac224ccf7f4dc0cd`: tests succeeded, jobs failed lint | runs `49824969840`, `49825020443`; jobs `153517322133`, `153517322722`, `153517501191`, `153517500375` |
| 5-8 | Observed at `90beeea1af391439fc3bb02b4cfcdeb8d7b81353`: all jobs succeeded | runs `49826256165`, `49826272016`; jobs `153521937730`, `153521938549`, `153521993896`, `153521993427` |
| 9-12 | Reserved for push and PR checks of the final accounting commit, Python 3.12/3.13 | Not yet executed at registration; actual identifiers/outcomes must be checked on PR #31 before delivery |
| 13-16 | Unused reserve for at most one further four-job verification cycle | Not executed at registration |

Every job that executes the analytical replay consumes one slot, including
retries and jobs interrupted after analysis begins. The actual count must be
checked at documentary close. More than 16 jobs is outside this envelope and
requires additional accounting; this is not a permanent allowance for future
sessions. Changed analytical code/references invalidate the per-job bound.

New conservative comparison budget: **16 × 1,491,671 = 23,866,736**.
Previous registered total: **4,475,013**, retained without subtraction.
New registered upper total: **28,341,749**. These are comparison-budget upper
bounds including unused slots, not counts of tests already performed, distinct
tests or independent observations. No p-value or economic validation is claimed.

Inputs, seeds and expected results remain unchanged; their SHA-256 identities
are in `CI_REPLAYS.md` and `PROTOCOL.lock`. The official registry points to this
file's hash. Final CI identifiers and the consumed-slot count can be appended to
the PR description without another code push. The separate official two-copy
reproduction of `history.json` remains blocked by disk space.
