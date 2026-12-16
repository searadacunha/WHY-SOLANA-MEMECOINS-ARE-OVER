# Dated supplement: shared cache queue

At **2026-12-16 15:17:08 UTC**, all **52 watchlist addresses** were submitted to
the existing host-wide queue as consumer `groups-20261216T135523Z`. The verified
snapshot has **52/52 requests in WAITING_CACHE**, each with one cache-processing
attempt. These are not network attempts. **RPC attempts and credits: 0**.

This supplements, without rewriting, `results/collector_request.json`, whose
earlier `NOT_SUBMITTED_NO_VERIFIED_SHARED_QUEUE` status was correct at creation.
The authoritative dated receipt is [collector_submission_20261216.json](collector_submission_20261216.json).
No new budget, counter, transport, dependency or persistent worker was created.

The existing clean infrastructure checkout was pinned to
`a579ce0b7069950fb414690c18d531fa236ce318`. Its `Collector.enqueue` API validates
requests and deduplicates subscriptions. `Collector.run(100, 30, code_identity())`
performed one bounded cache-only cycle under the shared exclusive writer lock;
its disk and state-quota checks remained enabled. The last heartbeat was
`STOPPED_AFTER_BOUNDED_CYCLE`. The live budget migration remains blocked by the
unreconciled legacy workers/counters documented in that commit's
`forensics_v2/docs/COLLECTOR.md`. Enqueuing is not permission to enable RPC.

Each request uses `getTransactionsForAddress` with the case-preserved address and:

```json
{
  "commitment": "finalized",
  "encoding": "json",
  "maxSupportedTransactionVersion": 1,
  "transactionDetails": "full",
  "sortOrder": "asc",
  "limit": 1000,
  "filters": {"blockTime": {"gte": 1789653323, "lt": 1797429323}}
}
```

This requests September 17 to December 16 at 13:55:23 UTC, with an exclusive
upper endpoint. The original archive tables used an inclusive endpoint; any later
recent-history analysis must explicitly reconcile that one-second boundary.
Pagination and backoff belong to the shared collector. No request was issued
directly to a provider. The receipt includes every request ID, collector file
hashes, input/config hashes and exact requested period.

## Snapshot and checks actually performed

Private snapshot:
`~/.local/state/solana-collector/snapshots/m1-20261216T151708Z-bae832a0/`.
Manifest SHA-256:
`0cee452cf8d63bef55b4888227bfd046fe180ea4f0e944f0a33ba236d777354c`.

The existing `verify_snapshot` rehashed the snapshot files and all referenced raw
objects. Assertions checked the pinned clean code, 52 distinct addresses and
request IDs, all 52 consumer subscriptions, address/window correspondence, and
zero network attempts. The submission script is retained privately at
`~/.local/state/wsmo-groups-20261216/submit_shared_queue.py`; its hash is in the
receipt. Executed invocation (original temporary script path):

```sh
cd ~/Projects/wsmo-infrastructure-m1-20261216
PYTHONPATH="$PWD" ~/.local/share/forensics_v2/venv/bin/python /private/tmp/wsmo-groups-submit-20261216.py
```

Recheck the immutable snapshot using the pinned collector CLI:

```sh
cd ~/Projects/wsmo-infrastructure-m1-20261216
~/.local/share/forensics_v2/venv/bin/python -m forensics_v2.collector verify \
  ~/.local/state/solana-collector/snapshots/m1-20261216T151708Z-bae832a0
```

The global snapshot contains **69 selected transactions**, shared with other
consumers; these are not 69 results of our requests. A read-only check of raw
account keys plus both pre/post token-owner lists found **19 distinct signatures**
touching the 85 registry addresses. All 19 are outside the requested 90 days:
October 15, 2024 to April 23, 2026. They are absent from our published raw sample.
They were not added to the audited graph and do not establish new recent coverage.
The [cache-review receipt](cache_review_20261216.json) dates this supplementary
check; it was not part of the earlier independent claims audits. Raw objects,
private cache paths and other consumers' individual records remain outside Git.

One first review command failed because the groups checkout shadowed the pinned
collector package. The successful review ran from the infrastructure checkout;
the failed invocation is not counted as verification.

Next: the collector owner must reconcile the legacy global budget and transport
before any live collection. Consumers can reuse the existing queued IDs; do not
create a second queue or quota. When snapshots cover these histories, create a
new dated registry rather than changing the archived results.
