# ANSEM transaction signatures and recipient role

**The deployer key alone signed the instruction to transfer 650 million tokens.** The signed message names the recipient in the associated token account instruction. It gives no evidence that the recipient approved the transfer, knew about it beforehand or controlled the deployer.

This optional offline audit covers the [pinned public evidence](https://github.com/searadacunha/WHY-SOLANA-MEMECOINS-ARE-OVER/tree/0fe9f55cbf742d5f7f5af027145471c628824332/investigations/ansem_network/evidence) from `ansem-network`. It complements the [existing ledger checks](https://github.com/searadacunha/WHY-SOLANA-MEMECOINS-ARE-OVER/blob/0fe9f55cbf742d5f7f5af027145471c628824332/investigations/ansem_network/code/check_ledger.py) by verifying every required Ed25519 signature over the reconstructed message. It does not contact a node.

## Reproduce

Use Python 3.12 or 3.13 with the optional `cryptography` package. The reference run used Python 3.12 and cryptography 50.0.0. The main project has no new required dependencies. If needed, install the package in a separate environment and obtain the research branch once from the repository root.

```bash
python3 -m pip install cryptography==50.0.0
git fetch origin ansem-network
```

With those prerequisites available, run offline. The default source is the exact Git object at `0fe9f55cbf742d5f7f5af027145471c628824332`, independent of the currently checked-out branch. A shallow checkout needs the pinned commit and its evidence blobs.

```bash
python3 -B audits/ansem-signatures/verify.py
python3 -B -m pytest -q audits/ansem-signatures
```

Alternatively, point the script at an extracted copy of `investigations/ansem_network/evidence`. Supply the three compressed files below under `raw/` plus the sibling table `creation_slot.json`. Set the environment variable for the optional end-to-end test. The synthetic tests work without the research branch. Only tests requiring Ed25519 skip when the library is absent.

```bash
export ANSEM_EVIDENCE_DIR=/path/to/investigations/ansem_network/evidence
python3 -B audits/ansem-signatures/verify.py --evidence-dir "$ANSEM_EVIDENCE_DIR"
python3 -B -m pytest -q audits/ansem-signatures
```

The [verifier](verify.py) checks all four SHA-256 digests before parsing each corresponding file. On success it prints JSON with full transaction identifiers for the highlighted messages. It exits unsuccessfully on hash mismatch, ambiguous JSON keys, malformed indexes, signature errors or inconsistent message/signature relationships.

## Expected results

| Capture | Rows | Legacy | v0 | Signature checks | Failures reported by RPC |
|---|---:|---:|---:|---:|---:|
| `key_txs.json.gz` | 31 | 12 | 19 | 34 | 1 |
| `creation_slot_txs.json.gz` | 114 | 0 | 114 | 115 | 109 |
| `lead5_by4_txs.json.gz` | 2,000 | 1,975 | 25 | 3,936 | 0 |
| Total before deduplication | 2,145 | 1,987 | 158 | 4,085 | 110 |

All 4,085 checks pass, including the signatures on transactions that RPC reports failed. There are **2,142 distinct transaction IDs, 2,142 distinct message byte strings, 4,081 distinct signatures and 139 distinct signing keys**. Three transactions occur in both the key and slot captures, one with two signatures. Every overlap agrees on the signed bytes and signatures. The key capture supplies `transactionIndex` and an empty `meta.rewards` array. The block capture omits that index and gives null rewards. No signature maps to different messages or signing keys. No message carries conflicting signature vectors.

## What the keys authorized

References follow the [archived ledger](https://github.com/searadacunha/WHY-SOLANA-MEMECOINS-ARE-OVER/blob/0fe9f55cbf742d5f7f5af027145471c628824332/investigations/ansem_network/EVIDENCE_LEDGER.csv). Key prefixes denote public keys only.

- **E07 and E14.** The first recorded mint transaction is signed by `yHCxHBEa` and the mint key `9cRCn9rG`. The two later overlapping messages are each signed by `9ryBR3Sn`.
- **E10.** Only `yHCxHBEa` signs. The associated account instruction names `GV6UUmNx` and mint `9cRCn9rG` for account `2U9XFtek`. The next instruction is Token-2022 `TransferChecked` with that same destination, that mint, authority `yHCxHBEa`, 650,000,000,000,000 base units and 6 decimals. Account creation, actual receipt and balance changes require separate execution evidence.
- **E09 and E12.** Two fee-program messages include the recipient's public key and 10,000 basis points under the ledger's instruction layout. Only `yHCxHBEa` signs each. The archived RPC records mark the earlier attempt failed and the later one successful.
- **E13.** The two later fee-push messages identified by the ledger each list the mint and recipient as static addresses and have only the deployer's signature. This check does not recalculate fee payouts.

The recipient key signs five distinct messages in this sample. Its earliest reported signing slot here is 428281794. No message has both the recipient and deployer signatures. These selected captures cannot establish the first signature in the wallet's full history or exclude other links.

## Order and proof limits

For slot 426930467 the stored table covers 114 of 1,551 reported transactions, including 18 citing this mint (5 successes and 13 failures). The verifier checks order within each of the two stored groups, uniqueness, index bounds and correspondence to the captured transactions. The three overlaps agree on zero-based positions 279, 1383 and 1384. These positions are metadata from the archive. They do not prove ordering independently, identify a Jito bundle or measure a reaction time. E10 is reported later in slot 426930558 at position 92.

The verifier serializes the header, static accounts, recent blockhash and compiled instructions with compact lengths. For v0 it also includes the version byte, table addresses and ordered lookup indexes. It verifies signature *i* against static key *i*. The RPC response supplies resolved lookup addresses, timestamps, slot, block index, fees, balances, execution status and inner instructions separately. The [tests](test_ansem_signatures.py) demonstrate that changes to this metadata can leave signatures valid while edits to signed instructions or lookup indexes fail. File hashes tie the replay to the archived bytes. This check does not independently establish chain inclusion, finality, account ownership by a person or coordination.

### Technical references

- Solana [transaction structure](https://solana.com/docs/core/transactions/transaction-structure), [versioned messages](https://solana.com/docs/core/transactions/versioned-transactions) and [RPC structures](https://solana.com/docs/rpc/json-structures).
- Solana [token transfers](https://solana.com/docs/tokens/basics/transfer-tokens), [Token-2022 instruction encoding](https://docs.rs/spl-token-2022-interface/latest/src/spl_token_2022_interface/instruction.rs.html) and [associated account instructions](https://docs.rs/spl-associated-token-account-interface/latest/src/spl_associated_token_account_interface/instruction.rs.html).
- [Ed25519 verification API](https://cryptography.io/en/latest/hazmat/primitives/asymmetric/ed25519/).

## Comparison with the December 2024 funding group

The verifier also reads three pinned [cohort summaries](../../forensics_v2/reports/nine_wallets/README.md). Their 15 credits agree on wallet, signature identifier, slot and amount. The reported credits total 44.652234 SOL. The sum of the nine mint results agrees with the wallet-level sum at +49.814925742 SOL. Removing the single best mint (+73.718218307 SOL) leaves **−23.903292565 SOL**. This descriptive concentration check was selected after reading the results. The 2024 summaries do not include signed message bytes here. Their consistency cannot identify a customer of the gateway attributed to ChangeNOW.

Across the 2,142 unique ANSEM transactions, compare the union of static and RPC-loaded keys to each 2024 role, preserving the original case. None of the 15 credit recipients, three funding signers, nine token creators, nine mints or seven other inflow keys appears. Two of 12 other outflow keys appear.

| Overlap | Transactions mentioning it | Successful per RPC | Signed by this key |
|---|---:|---:|---:|
| [Pump fee address](https://github.com/pump-fun/pump-public-docs/blob/main/docs/FEE_RECIPIENTS.md) `CebN5WGQ…` | 14 | 2 | 0 |
| [NextBlock tip address](https://docs.nextblock.io/getting-started/quickstart) `NEXTbLoCkB51…` | 4 | 0 | 0 |

An address mention does not establish a payment. These two public infrastructure labels explain both raw overlaps without requiring shared control. The addresses were classified after observing the overlaps. They provide no customer attribution or Jito bundle evidence. The test only checks direct equality in these archives. The [separate deBridge replay](../../research_validation/BRIDGE_AUDIT.md) evaluates a different set of transactions.

### Do the published intermediate addresses overlap?

The script separately checks the SHA-256 digests of the [sampled paths](../../forensics_v2/reports/fleet_structure/hypotheses.json) and [hub windows](../../forensics_v2/reports/fleet_structure/hub_float.json). It verifies that each listed second hop follows a reported first hop. Both 200-transaction path samples are incomplete. They overlap, so the two starting keys, four first-hop destinations and four second-hop destinations cover **eight distinct addresses**. None appears among the 3,722 ANSEM keys. There is also no match for the eight different first funders of the nine creators, or for the ten listed source and destination peers of the hub.

There is a real overlap **within** the 2024 summaries. The hub appears at the second hop and as the first observed funder of two creators. Two creators also appear among the first funders. These counts describe overlapping roles. Summing the 30 distinct sweep instructions gives 92.124121577 SOL. The first is dated 13 December 2024 at 08:56:02 UTC. The [reported 39 transfers on the return leg](../../forensics_v2/reports/fleet_structure/README.md#the-fleets-money-a-closed-ring) date from 20–25 November. Those earlier transfers cannot carry the December sweep proceeds. A cycle of addresses does not trace the same funds through time. These checks use the 2024 reports as archived, without a new chain query or an independent signature check on those transfers.
