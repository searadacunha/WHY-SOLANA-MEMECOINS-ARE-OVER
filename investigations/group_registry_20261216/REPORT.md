# Historical groups and the limits of recent visibility

**85 Solana addresses are inventoried in seven distinct observation sets. No new
successor or common owner is established.** Ethena and Ensemble remain unresolved,
separate aliases. ANSEM resolves here to mint
`9cRCn9rGT8V2imeM2BaKs13yhMEais3ruM3rPvTGpump`, not to an operator identity.
See [registry](results/registry.json), [watchlist](results/watchlist.json), and
[uncertainties](UNCERTAINTIES.md).

The reference instant is **2026-12-16 13:55:23 UTC**. The corrected registry became
available at **14:13:00 UTC**, after a successful preliminary replay. It cannot be
used as knowledge at earlier purchases. [Initialization](INITIALIZATION.json),
[correction](REVISION_2.json), [configuration](config.json).

## What was actually recalculated

The new, offline replay reads fixed public Git objects, not private wallet exports.
Main is pinned to `b35c4dc20ca83ff0dd8faf2e8bd19fb2c784d59f`; ANSEM to
`0fe9f55cbf742d5f7f5af027145471c628824332`. The legacy `forensics-v2` state at
`b75424bc46e1001a9018509d54bd7cc8275428f4` was inspected; the implementation reuses
the reviewed main decoder. Executable/configuration revision:
`92184df42881d91481b6d4a0b45c9d60696451e0`.

Three archived RPC files contain **2,145 records, 2,142 distinct transactions**:
31 key transactions, 114 creation-slot transactions (3 already in the first file),
and 2,000 BY4 transactions. **110 of 2,142** are reported failed by RPC and produce
no transfer edges. **6 of 2,142** have nonzero decoder residuals; those are exported,
not silently assigned to counterparties. The raw sample spans
**2026-04-19 23:11:31 to 2026-11-01 06:57:28 UTC**, slots **414353510–463999295**.
These are endpoints of selected records, not continuous coverage. Exact original
RPC collection times are missing; archived study dates do not fill that gap.
[Manifest and per-source counts](results/manifest.json), [transaction rows](results/activity.json).
The effective number of independent operators or observations is **unknown**:
transactions, wallets and launches are dependent, and none of these row counts is
an independent statistical sample size.

The retrospective graph has **1,846 nodes and 3,151 edges**: 173 imported ANSEM
summary edges, 45 imported fleet credit/sweep records, and 2,933 instruction
transfers recomputed from archived RPC. These counts describe the selected export,
not independent financial relationships. Imported summaries and transfers are
explicitly marked **not reverified**; sources, signatures and instruction paths
remain attached. Token accounts remain the endpoints of SPL transfers; owner
snapshots do not establish ownership at the instruction. This graph is complete
only for its stated import/decoder scope. [Graph](results/graph_retrospective.json).

## Recent activity that the archives can support

Windows are inclusive and end at the reference instant: 7 days starts December 9,
30 days November 16, and 90 days September 17, all at 13:55:23 UTC.
There are **zero selected raw transactions or launch rows in the 7- and 30-day
windows across all 85 addresses**. Every such wallet-window is `ACTIVITY_UNKNOWN`.
This is not a finding of inactivity.

Only three of the 85 addresses have records in the 90-day window:

| Address | Records within 90 days | First / last record, UTC | Evidence boundary |
|---|---:|---|---|
| `yHCxHBEaJW5tbndqC8JciSThr7U1cqLpdcsvHcx6PRe` | 34 launch rows | Sep 20 20:08:28 / Nov 2 16:39:43 | Recounted from the published token table; transaction bodies not re-read for these launches |
| `E94dd6pnFhE7LNbC7oSbyWmCCQ9kNoEhSa6cKN6brSAm` | 2 launch rows | Oct 4 20:06:52 / Oct 8 19:49:22 | Same boundary |
| `BY4StcU9Y2BpgH8quZzorg31EGE4L1rjomN8FNsCBEcx` | 1,000 raw transactions; 977 signed by BY4 | Sep 19 17:08:48 / Nov 1 06:57:28 | Historical service sample; no interval through December certified |

The 36 launch rows name every mint and creation signature in
`results/activity.json#reported_launches`, with dates and source CSV row numbers.
The full published launch table contains 952 rows; neither that historical total
nor the historical trading results are a new RPC reconstruction.

BY4's latest **sampled native balance** is 1,273,753,465 lamports on November 1;
its signature is in the wallet-window row. This is not a current balance or a
portfolio valuation. Current balances, wallet creation, latest buys/sales, total
receipts, exits and bridges remain unknown. This inventory does not classify
trades or bridges from token changes alone. Historical transfer records remain
available for downstream tracing; absent recent histories prevent recent cadence
or profitability estimates. [All 255 wallet-window rows](results/activity.json).

## Distinct groups, roles and successor leads

| Observation set | Addresses | Interpretation and next pattern to test |
|---|---:|---|
| ANSEM deployer network | 17 | 9 historically walked wallets with reported R3 financial links, plus 8 unwalked flow leads without that upgrade. No R4/R5 upgrade. Test repeated non-service funding and signed returns across launches only after complete dated histories. |
| Self-claimed wallet and flow recipients | 6 | One published wallet self-claim; five downstream recipients. Transfers do not extend that self-claim to the recipients. Separate gifts, fee receipts, trading and liquidity operations. |
| December 13, 2024 fleet | 15 | Historical coordinated-trading cohort, distinct from the ANSEM deployer set. Reported common sweep destination `ERGbjcz9fs95YKvM6zXqvEaicK4VPPo2JwNV8beGKZM4`; recent use and successors unknown. Test repeated non-service capital return, not common ChangeNOW access. |
| Gift recipients | 9 | Distribution recipients, no ownership group. |
| Early token traders | 14 | Trading on the same token is not an operator link. |
| Other unresolved roles | 10 | Senders, fee pushers and disputed attribution retained with their source caveats. |
| Infrastructure | 14 | Services, pools and protocol accounts; stop points for owner propagation. |

The watchlist contains **52 of 85** addresses: the first three sets and
infrastructure. Its eight successor **leads** are old unwalked recipients from the
deployer table, not newly discovered wallets. Every lead lacks recent history,
independent control evidence and matched controls. Alternatives include a payment
recipient, service customer or the same controller. No ownership probability is
assigned. First/last historical rows remain observations, not wallet birth/death.

**BY4 contradiction resolved as a dated role revision:** the old WALLETS row says
unclassified; amendment 14 and `LEAD5_BY4StcU9.md` classify it as a service under
the old plan for two sampled periods. Their reported counts are 574 and 979
counterparties, each over 1,000 transactions. These counts are not independently
rerun here. The old row is retained; the new role and sampled validity intervals
are separate. The named operator of that service remains unknown.

**10 of 14 infrastructure addresses touch multiple observation sets** in this
export. This measures a route by which naive graph propagation could merge them;
it is not a false-merge rate or proof of independence. No group merger or split is
performed. The historical fleet report's earlier join of bursts 140–142 was itself
superseded by its service-like sweep interpretation; this replay does not restore
that operator claim. [Crossings and denominators](results/clustering_limits.json).

No period/size/activity matched recent control sample or independent owner labels
are available. False-merge probability, statistical power and generalization
performance are therefore **not estimated**. These are exploratory descriptive
inventories, with no new hypothesis tests or p-values.

## Bundle evidence and causal use

- **Confirmed membership:** not established by the retained inputs. No bundle ID
  is invented from signatures, tips, a slot or the historical cohort label.
- **Coordinated execution inferred:** retained only as the historical fleet's
  reported interpretation, not a truth label.
- **Same-slot coincidence:** creation-slot membership alone carries this lower
  evidential meaning; transaction failure is preserved separately.
- **Unknown:** all transaction and graph bundle fields remain unknown without an
  archived membership response. This does not establish that no bundles existed.

Current Jito documentation describes a five-minute inflight lookup and recent
status checks; neither is an exhaustive history of third-party bundles.
[Jito documentation, consulted December 16](https://docs.jito.wtf/lowlatencytxnsend/).
The bounded source excerpt and consultation time are retained in
[source_review_jito.json](source_review_jito.json); no Jito endpoint was called.

The [causal graph](results/graph_causal.json) is empty **at the reference instant**
because this registry was constructed later. Future consumers may filter the
retrospective graph with `causal_edges(edges, decision_time)`, requiring both event
time and `available_at` not later than the decision. Financial returns discovered
later cannot be used to assign an earlier buying signal.

## Reproduce and continue

```bash
git fetch origin ansem-network
python -m forensics_v2.investigations.group_registry --out NEW_EMPTY_DIRECTORY
python -m pytest -q tests/test_group_registry.py
```

Locally tested with Python 3.13.1; requires the pinned Git objects.
The replay itself is standard-library-only. It refuses to overwrite an output
directory or to assign uncommitted executable/configuration bytes to a Git SHA.
No install script, third-party source copy, new dependency or paid service was
used. Source licences at both exact commits are hashed in the manifest. The
author-owned historical narrative remains unchanged; licence scope outside
`code/` is not expanded by this PR.

The useful improvement is a single dated registry with coverage and service stop
points, executable provenance checks and two identical fresh-directory replays
without RPC cost. It is not a demonstrated trading advantage.

See [verification](VERIFICATION.md) and [handoff/checkpoint](HANDOFF.md). Next:
resolve Ethena/Ensemble with one complete address and chain or source link each;
verify the shared collector lease, queue and global historical budget; submit the
prepared 52-address request under that existing budget; then rebuild a new version
with genuinely recent covered intervals and independently supported successor links.

**15:17 UTC supplement:** the shared cache-only queue subsequently became
available. All 52 requests were deposited and verified; all remain `WAITING_CACHE`.
No recent history or RPC cost was added. The earlier analytical outputs stay
unchanged. See [the dated submission receipt and checks](COLLECTOR_SUBMISSION.md).

## Deviations and data notes

This inventory is exploratory and unfrozen; historical studies stay unchanged.
The first replay exposed three equivalent empty-reward/index metadata differences;
their limited normalization is documented in [implementation notes](IMPLEMENTATION_NOTES.md).
Blind review led to required execution metadata, explicit residuals, raw SPL
account endpoints and both pre/post owner mentions, including zero-net owners.
The 45 reported fleet transfer rows were added for downstream path tracing after
the first provisional replay. Availability was advanced after corrected replay;
the two earlier local output directories are superseded. The new module was moved
beside the existing forensic investigations to reuse their package without changing
the historical dependency checker. No thresholds, labels or historical outputs were
rewritten. No hypothesis tests were run outside a registry; no new hypothesis tests
were run at all. Matched controls and power remain unavailable.
