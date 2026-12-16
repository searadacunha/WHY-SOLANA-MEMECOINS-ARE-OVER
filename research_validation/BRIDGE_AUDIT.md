# deBridge receipt replay and a timing control

Run these commands from the Solana repository root with Python 3.12. The script
uses the standard library and the repository's existing DLN decoders. It reads
only the public fixture manifest, the listed files and the two public link
tables. No endpoint, credentials or private caches are needed.

~~~bash
python -I -B research_validation/bridge_audit.py --check
python -I -B research_validation/bridge_audit.py --check --ansem-root ../ansem
~~~

If the script lives elsewhere, change its path and pass `--repo-root` with
the location of the main checkout. The optional second command expects a
checkout of `ansem-network` at commit `0fe9f55cbf742d5f7f5af027145471c628824332` containing the three compressed transaction files
under `investigations/ansem_network/evidence/raw/`. The saved JSON includes
their SHA-256 digests. The first command checks all fields except that optional
comparison. Both commands print JSON and leave the inputs unchanged.

[The separate Ed25519 check](../audits/ansem-signatures/README.md) authenticates the signed messages on the ANSEM side.

## Evidence and controls

The main case is `investigations/dark-maga/investigations/2026-11-06_debridge_base_bsc_solana/`.
The replay checks byte counts and SHA-256 for 231 cache files and 8 Solana
fixture files. It reuses `scripts/s13_orderid_check.py` to validate 88 unique
DLN orders against decoded events, chain provenance, transaction IDs and
amounts. There are paired receipts for 87 orders. One source signature
(`0xd7d6f9b4…` order) rests on the published index alone. Increasing each
decoded destination amount in memory by one base unit breaks all 123 EVM
event matches against the original Keccak order IDs.

The script also recalculates recipient balance changes from the 43 successful
Solana destination receipts. The same address received 42 credits totalling
1,959.953481803 SOL and one credit of 48,960.807840 USDC. These are gross
receipts. They establish neither profit nor who controlled the addresses.

For each source, enumerate every other delivery to the same address in the
same asset. The 42 SOL orders give 42 × 41 = 1,722 incorrect pairings. The
single USDC order has no comparable decoy. Classify all pairs with a delay
between zero and the inclusive limit using the published source timestamp
and the Solana receipt time. The successful DLN order ID supplies the label.

| Limit | Matching orders retained (43 total) | Incorrect candidates (1,722 total) | Of those, same source chain |
|---|---:|---:|---:|
| 10 seconds | 40 | 0 | 0 |
| 30 seconds | 43 | 0 | 0 |
| 60 seconds | 43 | 1 | 0 |
| 5 minutes | 43 | 3 | 1 |
| 1 hour | 43 | 14 | 9 |

Both exact IDs and exact destination amounts eliminate all 1,722 decoys in
this sample. On 1 October 2024, the Ethereum order `0xb98ffa8b…` at 23:54:47 UTC
was delivered two seconds later. The same recipient also received another
Ethereum order `0x0d14e07e…` at 23:59:13 UTC, within five minutes of the first
source. A time window alone admits both. The table counts candidates before
any tie-breaking. It does not estimate errors of a nearest-time matcher.

## Limits

These comparisons reuse one selected archive and one recipient. Pairs share
observations. The windows are descriptive and have no independent holdout.
The source times come from the link table. Cross-chain timestamps have limited
precision and are unsuitable for latency or trading estimates. The hash checks
test consistency with the stored evidence. No fresh chain query, consensus
proof or transaction-signature verification is performed here.

The optional cross-check deduplicates 2,145 ANSEM archive rows by transaction
signature. It checks slot, keys and signer lists agree across the three
repeated rows. Among 2,142 unique transactions, none of 3,722 static or loaded
keys equals any of 53 signer addresses across the 217 distinct Solana fixture
transactions in the bridge case. These signer sets include infrastructure.
Both archives are partial. This result cannot rule out indirect paths,
transactions outside the samples or common ownership.
