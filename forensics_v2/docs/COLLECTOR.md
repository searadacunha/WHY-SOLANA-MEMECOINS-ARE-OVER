# Mission 1: queue, cache replay and budget transition

This delivery is **cache-only**. It does not activate a live collector or change
SAR, launchd, n8n, historical studies or private ledgers. It supplies one shared
queue, bounded cache ingestion, immutable snapshots and a fail-closed RPC rollout
gate. There is deliberately no network fallback on a cache miss.

## Use and common interface

Use the existing Python 3.12/3.13 environment. No dependency is added. Configuration
is host-wide at `~/.config/forensics_v2/collector.json`, outside every worktree:

```json
{
  "state_root": "/absolute/private/solana-collector",
  "read_caches": ["/absolute/existing/SAR/state/cache/rpc"],
  "max_state_bytes": 536870912
}
```

The state directory must have mode 700. Original caches are read only. The worker
refuses writes under the machine's 13.5 GB free-space floor or above its state
quota; it never deletes data. SQLite WAL transactions serialize the small queue;
an exclusive stable `collector.lock` permits only one collector. No DuckDB writer
is added. Analysts read snapshots, not the live queue database.

```sh
python -m forensics_v2.collector enqueue /private/request.json --consumer trades
python -m forensics_v2.collector run --max-jobs 25 --max-seconds 30
python -m forensics_v2.collector status
python -m forensics_v2.collector verify /private/solana-collector/snapshots/RUN_ID
```

`request.json` contains exactly `method` and `params`, using the existing SAR RPC
shape. Supported methods: `getTransaction`, `getTransactionsForAddress` and
`getSignaturesForAddress`. Use raw `encoding=json`, explicit `commitment=finalized`
and `maxSupportedTransactionVersion=1`. Full history requires ascending order,
`transactionDetails=full`, a limit of 1–1,000 and a bounded blockTime filter.
Signatures and addresses retain their case. Transaction methods and signing are
absent. Repeated submissions attach consumers (`trades`, `groups`, `funding`,
`signals`) to the same job. Failed and successful transactions are both retained
when present in the requested data; a source filtered to successes stays filtered.

A page commits its observations, provenance and next cursor in one transaction.
The next page is queued automatically. Restarts reclaim `RUNNING` jobs only after
acquiring the exclusive worker lock. Saved parent pages are checked for repeated
signatures, ordering and cursors. Cache misses use bounded exponential retry times
(60 seconds through one hour), with no sleeping worker. Validation errors stay
`ERROR`, with the originals intact. They require investigation, not automatic
deletion of their checkpoints. An interrupted raw copy cannot become a completed
page. A contradictory body is retained as a second version and flagged.

Snapshots contain `manifest.json` plus compressed observations, requests, source
manifest, provenance links and consumer subscriptions. The envelope includes
`schema_version`, `run_id`, `code_sha`, dirty status, code file hashes, configuration
hash, actual slot/time bounds, import time, coverage and status. Raw source objects
are addressed by SHA-256 under the same private state root. `verify` rehashes every
snapshot file and every referenced raw source. Retain the manifest's own hash in
the receiving session's run log. Do not copy private snapshots into Git.

`first_seen_at`/`available_at` are the first import into this collector. Legacy
caches do not record authenticated collection times: these are **unknown**.
File mtime is stored only as a hint. Requested finalization is recorded separately
from independent verification, which has not been performed. Unsupported message
schemas remain `RAW_ONLY_SCHEMA_UNSUPPORTED`; they are not decoded as zeros.
Signature-only pages remain in the page evidence without invented transaction
bodies. `history_complete` stays false for these cache replays, even after a
pagination endpoint. An empty cached response, replayed three times, is still
only one historical response. Min/max slots are an observed envelope, not proof
that intermediate slots are covered.

The run limit is cooperative between jobs; decompression is capped at 32 MiB per
source. Snapshot metadata is currently materialized in memory under the bounded
state quota; this is not a high-volume streaming service. Exit 2 means a snapshot
was published with pending/error requests or contradictions. A normal completed
cycle records `STOPPED_AFTER_BOUNDED_CYCLE`; it does not promise future execution.
There is no scheduler installed by this change. Stop a foreground run with Ctrl-C;
committed pages remain usable and a claimed job resumes at the next invocation.

## One RPC budget: rollout gate and remaining blocker

PR #26 changes locking from the replaceable counter inode to its stable sibling
`credits.lock`. An old worker and a new worker therefore **cannot safely share
the counter while both are running**. Retrying under a new filename creates new
quota and is forbidden.

`Budget.shared()` reads only `~/.config/forensics_v2/rpc-budget.json`. It requires an
existing absolute counter path, the `sibling-v1` protocol, a reconciled total,
explicit migration acknowledgements and a current UTC day. Every charge checks
the authorization again under the lock. Missing counters, rollback below the
reconciled total, disabled/changed/expired configuration and malformed usage stop
the request. Production `RpcClient.call` refuses an ordinary local `Budget`;
injected test transports remain available. Existing cache reads are preserved;
the CLI uses `--credits 0` for an offline client. Do not enable live mode by merely
flipping the manifest's flags: those flags record a verified rollout, not proof
that legacy deployments have been migrated.

On 2026-12-16 the legacy SAR server was still running, with 4 configured workers,
0 active workers and a separate DuckDB ledger counting **attempts**, not weighted
Helius credits. The existing file counter read 139,222 credits. The SAR daily cap
read 2,500 attempts. These different units have not been reconciled. The historical
300,000 file ceiling is a preserved configuration value, not fresh authorization.
The new gate is disabled; the runtime and both original ledgers are unchanged.

Required live rollout, in this order:

1. Enumerate every consumer and automatic restart source. Block new admissions,
   let in-flight requests finish, then stop only the affected workers. Verify no
   process holds the old counter/database. Keep unrelated automations untouched.
2. Save counters, ledger rows, configurations and hashes. Reconcile attempts into
   provider credits by method and period, including retries and reservations from
   crashes. Do not sum unknown or overlapping counters as if they were disjoint.
   Preserve the old totals and unresolved differences. Confirm the already
   authorized remaining allowance; do not infer it from a working API key.
3. Route legacy SAR admissions through the collector queue, and move its actual
   network transport/reservation hook to this single worker. This adapter is
   **not implemented or deployed in this delivery**. Update the sandbox's allowed
   state path as needed. Other sessions must never invoke that transport directly.
4. Deploy the same sibling-lock implementation and canonical counter path to all
   remaining consumers. Keep the stable lock file. Configure the shared gate only
   after replay and concurrent-reservation tests pass against the migration copy.
5. Execute one bounded finalized read, verify reservations versus attempts and
   the raw response/checkpoint/snapshot chain, then decide whether recurring
   observation is authorized. Verify scheduler, heartbeat and stop procedure.
   If any step fails, keep online access disabled and continue cache-only work.

The gate constrains this version. It cannot retroactively constrain old code or
an independently written client. No claim of a unified live quota is made before
the above transition.

## Comparison and provenance

The existing `rpc.py`, decoder, cache format and PR #26 were reused. The unfinished
observatory worktree was inspected and left intact; unrelated quote/fee adapters
were not copied into this smaller infrastructure change. Exact upstream files,
SHAs, hashes and collection time are in `COLLECTOR_PROVENANCE.json`. No upstream
implementation or test was copied, installed or executed. Both inspected root
licenses are MIT at the commits listed below; notices remain with the private
inspection copies. Package build metadata was read; no installer was run.

| Problem | Upstream / component at commit | License | Decision, integration cost and risk | Measurement |
|---|---|---|---|---|
| Stable cross-process lock identity | `tox-dev/filelock` `4c4abac519b50d008119a103f010562b308be53a`, `_native/_unix.py`, `_descriptor.py`, file-identity and fork tests | MIT | Compare only; existing `fcntl.flock` suffices on Mac/Linux. Adding the cross-platform package/build chain does not reconcile old lock protocols. | Local 8-process test must admit exactly 100/200 requested credits; no upstream performance claim. |
| Retries and transport limits | `michaelhly/solana-py` `ed845e0ccb7cf870d97b258b9b7ae39c9819ab26`, `async_http_provider.py`, async-client tests | MIT | Compare only; its limiter is per provider instance, not a durable host-wide quota. Async conversion plus six declared dependencies is unjustified for cache replay. | Existing 56 scripted RPC checks cover reservation/retry/integrity; no network latency benchmark. |

At inspection their latest commits were dated December 15 and December 13,
respectively; this establishes recent activity, not quality. Upstream tests were
read, not reported as passing locally. The provider comparison confirms why a
transport library alone cannot solve the migration.

## Verification

```sh
python -B -m pytest -q forensics_v2/tests
python -B -m pytest -q --ignore=investigations/dark-maga --ignore=investigations/dark-maga-archives --ignore=investigations/dark-maga-history/objects
ruff check . --extend-exclude investigations/dark-maga,investigations/dark-maga-archives,investigations/dark-maga-history/objects
python forensics_v2/publication_guard.py --branch main --commit HEAD
python code/check_no_secrets.py --require-clean
```

Synthetic checks cover abrupt process death and restart, a failure before a page
commit, conflicting bodies, repeated signatures across pages, same-slot signature
history, v0 loaded accounts, unsupported schemas, failed execution, cache misses,
low disk, quota exhaustion, snapshot tampering and concurrent reservations. The
two private-ledger publication tests cannot run when their historical private
inputs are absent; a skip is not a pass. Exact cycle measurements and executed
checks belong in the dated validation report and private run manifest.

## Extension réseau du 16 décembre 2026

Le protocole réseau 2 et le raccordement SAR sont décrits dans [COLLECTOR_NETWORK.md](COLLECTOR_NETWORK.md). Le cycle cache historique ci-dessus reste distinct de la validation réseau.
