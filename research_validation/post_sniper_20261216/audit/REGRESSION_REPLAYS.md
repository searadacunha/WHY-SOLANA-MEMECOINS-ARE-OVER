# Retrospective ledger completion for regression replays

The claims review found two real-data replay invocations outside the new runner's
ledger call. Both were the existing `test_frozen_panel_replay` at
`research_validation/test_closed_hour_replay.py:61`, executed by the full research
test suite on 16 December 2026:

1. The invocation begun at 14:25:24 UTC returned `52 passed, 14 subtests passed
   in 29.08s` in the session's tool output.
2. The invocation begun at 14:35:20 UTC returned `57 passed, 14 subtests passed
   in 13.84s`; its complete stdout is `audit/test_research_final.log`.

Each calls the identical `closed_hour_replay.run()` on the same public panel,
performing two existing searches and their diagnostics. No new rule, threshold
or data was selected. These are deterministic regression repeats, but this
study's deliberately conservative convention counts repeats too. Their omission
from the initial registry was an error, corrected by an additional official
registry row; the original row and output are unchanged.

Exact counters were not instrumented in these two pytest processes. Charge each
the **upper bound of 1,491,671 comparisons**, the entire registered analysis
invocation: it includes the same `run()` plus an additional refit and additional
diagnostics. Thus 2,983,342 is a conservative accounting bound for these repeats,
not an observed count of distinct tests. The official registry total becomes
4,475,013 under this conservative accounting. No inferential significance is
claimed. The duplicate-run family is fully disclosed without rerunning it again.

The other tests in those two suites use synthetic fixtures. Later independent
claims arithmetic is verification of these outputs, not additional variant
selection. Official fresh-copy reproductions do not append new ledger rows by
the study workflow's explicit reproduction rule.
