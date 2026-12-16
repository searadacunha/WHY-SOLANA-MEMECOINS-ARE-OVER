# Accounting code review, 2026-12-16

Scope: `trades_2024.py`, `trades_ledger.py`, `trades_report.py`, the decoder and
their relevant tests at base `b35c4dc20ca83ff0dd8faf2e8bd19fb2c784d59f`.
No historical private results were available for this review. These are software
counterexamples using invented data, not a measurement of errors in the owner's
history. Do not silently regenerate or replace old reports with changed rules.

| Finding in historical code | Reproducible counterexample / consequence | Additive recovery path |
|---|---|---|
| `classify`, `token_table`: first token decides the class; full native delta copied to every mint | One -1 SOL transaction with token A +100 and B -50 books 2 SOL spent and negative units bought for B | Snapshot keeps one wallet/transaction economic delta and the entire token-delta vector; per-mint allocation remains unresolved |
| `match_cards`, `attribution`: contradictory mint fragment does not remove a ticker match | Same ticker and figures, different mint fragment still produces `CERTAIN` | Explicit evidenced registry; no card-based ownership upgrade in recovery |
| `capital`: closing balance is computed from the same deltas used by its assertion | Snapshots 100→90, 70→60 produce computed close 80 instead of observed 60 | Compare actual snapshots; surface each gap and retain incomplete status |
| `continuity`, `capital`: same-slot input order can create wrong boundaries | Reversed 110→120, 100→110 creates a false gap | Use stored transaction index; otherwise report unknown order |
| `tips_of_legs`: integer division loses remainders; lookup by signature can charge another wallet | 11 split over two trades becomes 5+5; a shared signature can duplicate another wallet's tip | Record exact payer-transaction tips; leave trade linkage unresolved |
| Decoder defaults absent token arrays to empty | A missing SPL balance array can look like no token movement | Recovery validates presence and structure before using the decoder |
| `usd`: values the full native delta as a deposit | 1 SOL to deposit, 2 SOL elsewhere, plus fees is all labelled deposit | Keep individual transfer edges, fees separately; USD remains unavailable |
| `reconcile`: dictionary keyed by wallet/mint/open-second loses duplicates | Two same-second trips with amounts 10 and 20 can collapse to one with 20 | No trip reconstruction in recovery; future trip reconciliation must validate uniqueness |
| `pnl_markdown`: validation wording is unconditional | A differing reconciliation can still say “Same figure” | Snapshot status never asserts historical agreement |
| `extract`: direct gzip output can remain readable after a partial failure | Some whole wallets may be omitted without creating a continuity gap in others | Isolated run directories, incomplete marker, per-input counts and manifest |
| `token_meta`: missing responses are not persisted by mint/status | Missing metadata can later become no card match | No metadata collection or ticker inference in recovery |

The first independent review reproduced the numerical counterexamples through
pure functions extracted from the source with AST, without executing collection
or reading private data. The partial-output and metadata findings are static
code-path findings. Transaction failure handling was positively checked: failed
instructions do not become transfers, while network fees remain.

`tests/test_ledger_snapshot.py` exercises the recovery path on invented transfers,
WSOL, rent refunds, failed transactions, tips, mixed wallet roles, gaps that cancel,
same-slot ordering, malformed caches, exact large integers, private output modes
and reproducible exports. These tests establish behavior on those fixtures only.
They do not certify the old report, validate wallet ownership, or finish the two
interrupted historical reviews.
