# ANSEM: observed convergence, unresolved common control

Supplemental exploratory audit, 16 December 2026. **Local convergence to the
deployer and to `FkCcgvCo` is established in the captured transactions. A common
controller spanning the historical wallet groups and the publicly claimed ANSEM
wallet is not established.** This does not exclude undiscovered indirect links.

All amounts below are recalculated offline in this run unless explicitly marked
historical. The original reports, amendments, frozen studies and PR #28 are
preserved. The branch is based on PR #28, not merged into production.

## Entities and dates of availability

| Entity | Exact reference | Status |
|---|---|---|
| Token | `9cRCn9rGT8V2imeM2BaKs13yhMEais3ruM3rPvTGpump` | Selected ANSEM mint; the name alone is not its identity |
| Deployer | `yHCxHBEaJW5tbndqC8JciSThr7U1cqLpdcsvHcx6PRe` | Creation signer in slot 426930467; human owner unknown |
| Publicly claimed wallet | `GV6UUmNxz2RpKxmNAPadYKb7uQpszwqQAu3qLJxVdC52` | Linked by `@blknoiz06` in the archived post of 16 June 2026, 20:59:26 UTC |
| Financial counterpart | `FkCcgvCoR6p6BRucCnU1t1DXP97Y3rJeMYBiU1o31nuv` | Signed financial links to deployer; human owner and service status unresolved |
| Ethena | No address supplied or resolved | Separate, unresolved alias; not equated with ANSEM |
| Ensemble | No address supplied or resolved | Separate, unresolved alias; not equated with ANSEM |

The twelve selected addresses are the ten documented burst senders plus the
deployer and publicly claimed recipient. Membership was chosen with hindsight
on 16 December, not available as a predictive label on 16 June. Historical
"family" labels were published on 3 November. Event times describe chain
metadata; role classifications are retrospective unless a dated source is given.
The ten senders are not ten independent groups or ten verified human operators.
The number of independent controllers and the effective sample size are unknown;
address and transaction counts are not independent observations.

The archived primary-source response for [the wallet post](https://x.com/blknoiz06/status/2066989048497905753)
was collected on 3 November at 09:41:54 UTC. Its author, expanded pump.fun profile
link and ID-derived timestamp agree. The original X page and FxTwitter endpoint
could not be read live on 16 December. This is an archive verification, not a
fresh verification of the account's current control or of a person's identity.
The [denial of AVAZvHLR](https://x.com/blknoiz06/status/2066991697842655572)
is separately archived; the third-party Kolscan attribution must not be promoted
to a public self-claim.

## Recomputed money paths

Source: [results/summary.json](results/summary.json), instruction-level
[ledger](results/evidence_ledger.csv), and [dated graph](results/graph.json). Exact
signatures, instruction paths, quantities, authorities, source/destination token
accounts, owners, signers, fees, slots and source hashes are in those files.
RPC-reported success is distinct from independently established finality.

| Observed path, 16 June UTC | Amount | Interpretation |
|---|---:|---|
| Ten senders → deployer, 21:01:38, slot 426929835 | 79.233316361 SOL | Ten outer System transfers, each signed by its source; direct convergence before creation |
| Six of the nine other burst senders → FkCcgvCo during the selected day | 103.944783019 SOL | Shared destination; this excludes FkCcgvCo sending to itself. These transfers precede the launch and are not its proceeds |
| Deployer → FkCcgvCo, 18:09:47 | 13.968679299 SOL | Predates this token's launch and sales; cannot carry their later proceeds |
| Deployer → FkCcgvCo, 21:40:25, slot 426935666 | 147.876822828 SOL | Signed direct return to a prior funder after the launch; no human attribution |
| Seven ANSEM sales, 21:06:29–21:06:38 | 161.030005698 SOL gross receipts; 159.405670644 SOL net owner gain | Each matched to a PumpSwap sell, token debit to the named pool, WSOL receipt from it, and unwrap |

The later return is
[`2L5QEaXu…`](https://solscan.io/tx/2L5QEaXuF4PHMA6ToV9eKzEDw2qgjZ1DeAcVexeoxBtVadM4YsfZHX4YxZw5BpoCeEbom7BRMvJ3ZyjP5cEqzvN4),
outer instruction 2. Its source is the deployer, which signs and pays the fee.
Its reported balance is 166.153733515 SOL before and 18.276901187 SOL after;
the 147.876822828 SOL payment plus 0.000009500 SOL transaction fee exactly
accounts for that change. This proves available funds in this receipt, not their
origin across the preceding incomplete history.
The earlier return is
[`Tb6jZNMx…`](https://solscan.io/tx/Tb6jZNMxXQ4ZoVEGgdnQZn9A5G6fFjhJWGWWh3RoPa59tNz4wkx5H3cYyJyLow9FQWjYcKvTCqeDGiS6WqR49KT).

**Attributable bounds:** of the seven observed sales' gross receipts, **0 to
147.876822828 SOL** could be represented in the later payment. The lower bound
is zero because the selected captures do not certify every intervening movement
or the origin of the mixed balance. The earlier payment has a bound of zero
relative to these later receipts. These are conservative, marginal bounds
conditional on these observed receipts; they are not additive across payments,
do not trace identifiable lamports, and do not estimate total launch profit.
Fees and native/WSOL/rent balance changes are retained separately; fees are not
silently treated as another wallet's receipt.

```mermaid
flowchart LR
  S[Ten selected senders] -->|79.233316361 SOL at 21:01:38| D[Deployer yHCxHBEa]
  X[Six of nine other senders] -->|103.944783019 SOL before launch| F[FkCcgvCo]
  D -->|147.876822828 SOL at 21:40:25| F
  D -->|650 million tokens at 21:06:25| A[Publicly claimed GV6UUmNx]
  D -->|1 SOL on July 1| H[Unclassified 49SecDmF]
  A -->|1 SOL on July 2| H
```

Arrows are transactions, not ownership links. The token gift needs no recipient
signature. The sampled convergence supports an organized financial relationship
within this local network, but an execution service, shared trading tool,
custodial arrangement or several cooperating actors remains possible. No rarity
test distinguishes those explanations here. Independent reactions to public
events can explain timing but do not erase the observed signed transfers.

## What links to the publicly claimed wallet

**One shared recipient is directly verified on both sides.** The separately
replayed [historical cases](results/historical_cases.json) show two outer System
transfers to `49SecDmFPyFKphUKckC8oWDxKQWp5NN4QD8Wg6CT6Gy3`, each signed by its
source and each for exactly 1 SOL:

| Source | UTC | Slot | Signature, instruction |
|---|---|---:|---|
| Deployer yHCxHBEa | 1 July 2026 18:49:24 | 430149024 | [2HuRxiKP…](https://solscan.io/tx/2HuRxiKPvVbm69afyUWBPd6w8ADnZeyPxgB8HrPg55ktnv2Xo4gvXBXAvwkj2dW9N66PpW9eJpESoCvn46fske34), 2 |
| Publicly claimed GV6UUmNx | 2 July 2026 13:30:52 | 430315982 | [2ZUDY5j8…](https://solscan.io/tx/2ZUDY5j8nLqNMZcxVy41NZBXpz49DRQMvs6jsBoEinY8Wbw7bPKzCpNUshenkdZcU54J3fm5Egnxe5UFErKnCC5L), 2 |

This establishes a common destination, not a transfer between the two senders,
control of the recipient, or return of token proceeds. Its service status and
onward beneficiaries are unresolved. A common provider or independent payments
are live alternatives. The historical report covered only April–July 2024 and
25 June–15 July 2026 for this hub; that coverage was not extended here.
Source: [pinned historical report, “What still looks odd”](https://github.com/searadacunha/WHY-SOLANA-MEMECOINS-ARE-OVER/blob/0fe9f55cbf742d5f7f5af027145471c628824332/investigations/ansem_network/REPORT.md#what-still-looks-odd).

The launch signer and the claimed wallet are distinct keys. The original
650-million-token transfer is replayed with authority `yHCxHBEa`; `GV6UUmNx`
does not sign it. Two incoming token transfers from the deployer to that wallet
are present in the new day's snapshot: 20 million units of a different mint and
650 million ANSEM. These establish receipt, not prior agreement or control of
the sender. The separately replayed historical cases include fee-setting and
fee-push transactions: caller, fee payer and beneficiary remain separate roles.
A fee push that needs no beneficiary signature is not evidence that the
beneficiary operates the caller, nor a voluntary SOL payment by that caller.

**An apparent token return is contradicted as a holder-signed return.**
The historical transaction
[`kSURJqBp…`](https://solscan.io/tx/kSURJqBpNNCYUb6r3EWzLRP4hBDkL4NCUk6zE1xJHuYn9MVEiVk7LJ3rqA7iJ1qyDQtW6xwi7VH1VQFRfSvMqCz)
on 29 June transfers 10,000 tokens of mint
`278DWFskyaXcFy73rgtd4z1ao5PhLCQXKCWvSUqRGmsg` from an account owned by
`GV6UUmNx` to one owned by the deployer. Its sole signer, fee payer and transfer
authority is `FJ2Q9YPYucxPAHnjWzxM6JRJ6qmz5CUsv695dqx5mhhj`.
The historical report identifies a permanent delegate. This replay independently
verifies the different authority and absent holder signature; the mint-extension
state at that slot was not recovered, so that extension classification is still
historical, not freshly proved. This is precisely the mechanism allowed by
[Solana's permanent-delegate extension](https://solana.com/developers/docs/tokens/extensions/permanent-delegate).
Prior delegation or a private agreement is not ruled out; neither is established
by this transfer. It cannot prove a voluntary decision by the holder.

The [original CTO statement](https://x.com/blknoiz06/status/2075325346547650772),
"I CTOd the $ANSEM token", is dated **9 July 2026, 21:04:54 UTC**. The archived
primary response was collected on 3 November at 09:50:56; its author and date
agree with the identifier. It is a community-takeover claim after the 16 June
creation. Reading it as "I created/deployed this token" is unsupported.
Public wallet self-claim, community takeover and human identity are different
propositions; no civil identity is inferred here.

## Other groups, hubs and bridges: support and contradictions

PR #28's scripts were executed again. All **4,081 distinct Ed25519 signatures
over 2,142 distinct transactions** pass. Its public 2024 summaries reconcile
**30 sweeps totalling 92.124121577 SOL**. The eight distinct sampled path keys,
eight creator-funder keys and ten hub peers have no exact key overlap with that
ANSEM archive. This is a bounded equality check, not an indirect-path search.
The reported November return leg precedes the December sweeps; that particular
cycle cannot be a return of the later receipts. These 2024 figures are replayed
from published summaries, not independently revalidated chain receipts.

The bridge replay validates **88 exact deBridge orders**, of which **87 have
paired receipts** and one source rests on the published index alone. The sampled
43 Solana deliveries and the ANSEM archive have no signer overlap. The original
five-minute test admits three false candidate pairs among 1,722 incorrect
pairings; exact IDs admit none. None of these facts rules out a different bridge,
beneficiary or path. No new Wormhole or deBridge receipt linking the local
convergence to `GV6UUmNx` was obtained. Amount/time similarity is not a bridge
match. See [the retained PR #28 audit](../../research_validation/BRIDGE_AUDIT.md).

The [13 November amendment 14](https://github.com/searadacunha/WHY-SOLANA-MEMECOINS-ARE-OVER/blob/0fe9f55cbf742d5f7f5af027145471c628824332/investigations/ansem_network/AMENDMENTS.md)
overrides the older BY4 table: `BY4StcU9` had **574
distinct counterparties in 1,000 successful transactions ending at its 20 April
funding of the deployer**, passing the historical plan's service rule. This
classification is historical and was not recomputed here. It cannot be used as
a personal link in that window. The separate June/group-chain dates must not
inherit that classification without a dated test. A service may have several
customers, or one; it does not prove either common or different ownership.
ChangeNOW/exchange customer allocation remains opaque. Pools, fee accounts and
tips are not customer-control evidence. No unclassified hub has acquired a
personal label in this audit.

## Coverage, cost and limits

The new fixture contains **1,380 distinct raw transactions** selected from **241
cache files**, with **6,585 decoded transfer instructions**. Its observed range
is **16 June 2026, 00:08:39–23:57:05 UTC**, slots **426740112–426956329**.
This min/max range is not continuous coverage. The requests include successful-
only address-history pages; the zero failed transactions in the selected fixture
is not a measured failure rate. The 31 historical key transactions are separately
replayed, including a failure. Their period is separate from the new fixture.

The snapshot records source request parameters and SHA-256 per cache file, plus
the archive-read time. **Original cache collection timestamps are unavailable**;
zero gzip timestamps are unknown, not 1970. RPC metadata (including loaded keys,
balances, slot, block position, execution and finality) is not authenticated by
Ed25519. The local decoder enforces global lamport conservation including fees;
per-account and token residuals are exposed, not asserted to vanish everywhere.
Logs and compiled instructions remain in the compressed raw fixture.

New chain RPC attempts: **0**. New RPC credits: **0**. No paid service, endpoint,
secret, personal export, trade signature, transaction submission or daemon was
used/created. Historical collection expenditure is unknown from this cache.
The external disk was unavailable. The legacy collectors' counters do not prove
a shared global budget, so no worker was relaunched and no new quota was created.

## Verdicts

| Proposition | Verdict | What separates support from proof |
|---|---|---|
| Selected wallets converge financially on the deployer and FkCcgvCo | **Established** | Exact signed outer SOL transfers, scoped to the captures |
| The deployer and publicly claimed wallet both paid 49SecDmF | **Established** | One signed 1 SOL payment each; recipient's role and controller unknown |
| Several independently defined historical groups converge on one ultimate beneficiary | **Not established** | Local seeds are related, other groups and exits are partial; custodial breaks remain |
| The local converging wallets have common operational control | **Not established** | Repeated signed consolidation is compatible with coordination; shared operator/service/tool alternatives are not discriminated |
| A common controller links those groups, the deployer and the publicly claimed wallet | **Not established** | Gifts/fee benefits do not prove consent; no qualifying path demonstrated |
| `@blknoiz06` publicly claimed GV6UUmNx | **Established in the archived primary response** | Current original page unavailable; no independent human-identity proof |
| yHCxHBEa is the launch key | **Established in the archived creation message** | Different from the public recipient; human operator unknown |
| `@blknoiz06` claimed a later community takeover | **Established in the archived primary response** | July 9 statement, not creation claim |
| GV6UUmNx directly signed the apparent token return to the deployer | **Contradicted** | Holder absent from signers; another authority signed; prior consent unknown |

"No path found in the covered data" never means "no link is possible".

## Deviations and data notes

- This entire add-on is post-hoc and exploratory. No historical frozen plan,
  threshold, cohort or report was changed. No significance tests or population
  prevalence claims were added; statistical power for common control is unknown.
- Code review corrected permissive metadata handling and the distinction between
  owner and instruction authority. All final figures come from the committed
  code, not the intermediate runs retained locally.
- An intermediate calculation used net owner gain for the sales bound. The final
  version uses observed gross WSOL receipts and keeps net gain as a diagnostic;
  a synthetic counterexample covers the difference. Individual bounds cannot
  be added across payments.
- Recalculated July payments to 49Sec were added to the narrative during the
  claims review to avoid omitting a shared recipient already in the key cases.
  This did not change the calculation or the June-only snapshot selection.
- Missing collector ownership/budget and missing primary live pages restricted
  this run to cache replay and archived public statements. No missing period was
  silently interpreted as inactivity. Ethena/Ensemble remain unresolved.

## Reproduce and continue

Use Python 3.12 with the already available `cryptography==51.0.1` and
`pytest==9.2.0`; both were already installed locally. CI declares the same pinned
cryptography version explicitly. The new `replay.py` carries its own MIT SPDX
identifier and Benjamin Da Cunha copyright. The two reused repository modules
are pinned by the execution manifest and were not copied or modified. The root
license explicitly names `code/`; it does not explicitly settle the scope for
`forensics_v2/` or `audits/`. Those existing files are used in place on behalf of
the repository owner, without asserting a new third-party licensing grant.
Cryptography's installed
metadata declares `Apache-2.0 OR BSD-3-Clause`; notices remain in its installation.
No upstream installation script was executed.

Verification: **116 tests passed, zero skipped**, covering the new replay,
PR #28 signatures, publication guard and existing main reliability regressions.
Two fresh Git archives with isolated HOME directories reproduced all six
deterministic artifacts byte-for-byte, with original inputs unchanged. See
[verification.json](results/verification.json) and
[reproducibility.json](results/reproducibility.json) for commands, runtime,
timestamps and hashes. The PR #28 [signature](results/pr28-signatures.json) and
[bridge](results/pr28-bridges.json) results were also regenerated.

From the repository root, with the pinned ANSEM Git objects available:

```bash
python3.12 -B audits/ansem-convergence/replay.py replay \
  --fixture audits/ansem-convergence/transactions.json.gz --out /tmp/ansem-replay-new
python3.12 -B audits/ansem-signatures/verify.py
python3.12 -B research_validation/bridge_audit.py --check --ansem-root /path/to/ansem-network
ANSEM_EVIDENCE_DIR=/path/to/ansem-network/investigations/ansem_network/evidence \
  python3.12 -B -m pytest -q audits/ansem-convergence audits/ansem-signatures
```

Choose a nonexistent output directory: overwriting evidence is refused. The
deterministic artifacts are summary, ledgers, graph and historical cases;
`execution.json` intentionally records each execution's SHA/time. The fixture
hash is checked against [inputs.json](inputs.json). The selected inputs are not
a statistical holdout and this add-on is not a new formally frozen study.
The focused ledger is published; the full CSV/JSONL ledgers are regenerated
locally and ignored by Git to avoid duplicating the entire compressed fixture.
The original execution manifests retain code commit `a3daf8b` and its original
`code/ansem_convergence.py` path. CI subsequently required moving the entry point
to the audit directory because `code/` is reserved for the legacy stdlib-only
measurements. The calculation is unchanged; the integration replay and its
output comparison are recorded separately rather than rewriting the first run.

The next step is **a single shared collector** recovering FkCcgvCo and deployer
history across the 16 June returns, then the family exits and the unclassified
shared hubs. [COLLECTION_REQUEST.json](COLLECTION_REQUEST.json) prioritizes exact
targets and missing evidence. It is prepared, **not submitted to a verified
collector queue**. It authorizes zero new attempts until a global budget and
ownership of the queue are verified. No continuing execution is claimed.
