# Implementation notes, 16 December 2026

Exploratory inventory; prior report contents and first provisional replay seen.
No historical protocol, frozen file, README or label has been modified.

- The first replay stopped on three duplicate transactions: their signed content,
  balances, error status, slot and time agreed; only `transactionIndex` and empty
  rewards represented as `[]` versus `null` differed. The replay now normalizes
  only these optional metadata differences. Other conflicts still fail.
- Blind code review found that a missing `meta.err` could be read as success by
  the shared decoder. This new caller requires the field and instruction fields;
  the historical decoder remains unchanged. It exports residuals and unavailable
  inner instructions rather than claiming exhaustive movement reconstruction.
- Token account owners in the shared decoder come from pre/post snapshots. The
  new graph preserves raw transfer accounts and marks owner snapshots separately;
  it does not assert instruction-time ownership. Activity counts include account
  keys and token-owner mentions, and distinguish signing from passive appearance.
- The complete published ANSEM graph is preserved as reported evidence. For the
  historical fleet, 15 credit and 30 sweep records are also imported from
  `group15_detail.json`; gateway/common-destination addresses come from the public
  fixture `h2w6_public_txs.json`. These 45 rows are reported transfers, not 45 newly
  decoded transactions. They provide paths for session 4 without private inputs.
- Infrastructure entries survive collisions with the wallet table; graph nodes
  carry stop flags. All edges prohibit automatic owner merging regardless of role.
- First registry availability is pinned only after a complete exploratory replay.
  It is an upper bound on this run's initial knowledge, not the original RPC
  collection time or the time of later reproductions. New sources, new assignments
  or extensions require a new version and new availability time. Reproduction
  verifies executable/configuration bytes against the recorded Git revision.

These are evidence-handling corrections and an explicit historical path export.
They introduce no performance test, statistical threshold, probabilistic ownership
score or confirmed successor. The incomplete archives cannot support matched recent
controls, empirical false-merge rates or power calculations.
