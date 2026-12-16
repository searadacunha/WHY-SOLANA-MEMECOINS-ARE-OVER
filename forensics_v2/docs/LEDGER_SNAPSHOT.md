# Offline personal-ledger recovery

Engineering addition, 2026-12-16. The historical plans, classifications, inputs,
reports and README files are unchanged. This is a cache reconciliation tool, not
a new trading hypothesis or a rerun of the historical private study.

`investigations/ledger_snapshot.py` reuses `trades_ledger.row_from_raw` and the
existing decoder. It reads the existing `rpc_raw/tx.sqlite` format directly in a
read-only SQLite transaction. It never constructs a network client, changes a
credit counter, installs a dependency or accesses a signing key. It is suitable
for sessions waiting for the shared collector; it does not replace that collector.

## Explicit attribution

Supply a private JSON list of objects with `wallet`, `role`, `source` and
`available_at` (UTC evidence-availability timestamp, or null when unknown).
Roles are `declared_wallet`, `verified_attribution`, `candidate` and
`exchange_deposit`. A role is supplied evidence, not a discovery by this tool.
Only the first two are eligible for the internal-personal-transfer flag.

Addresses are validated and remain case-sensitive. No sender to an exchange
deposit is added to the registry automatically. A shared funding source, bot,
hot wallet, ticker or screenshot is not an ownership proof. Screenshot candidates
need chain, exact mint, wallet and transaction signatures, with ambiguous or
contradictory matches retained as unresolved.

## Reproduce

From the repository root, using the existing forensics Python environment:

```bash
python -m forensics_v2.investigations.ledger_snapshot \
  --cache /path/to/private/rpc_raw/tx.sqlite \
  --wallets /path/to/private/wallet_registry.json \
  --start 1727740800 --end 1738540800 \
  --run-id recovery-example --parquet
python -m pytest -q forensics_v2/tests/test_ledger_snapshot.py
```

The requested interval is UTC, half-open, 2024-10-01 through 2025-02-02 inclusive.
Arguments must be explicit; no historical wallet perimeter or count is assumed.
Outputs go only to ignored `forensics_v2/private_trades/snapshot_runs/<run_id>/`.
Existing runs are refused. Directories are mode 700 and final files mode 600.
An `INCOMPLETE` marker remains if an operation fails. A finished manifest still
reports `PARTIAL` or `PARTIAL_WITH_ANOMALIES`; it never certifies a complete history.

## Outputs and conventions

| File | Meaning |
|---|---|
| `rows.csv`, optional `rows.parquet` | One row per registered wallet and observed transaction; token deltas and technical movements are structured JSON columns |
| `observations.csv` | Actual pre/post native and per-token-account snapshots |
| `balances.csv` | First/last observed balances, exact delta sum, individual gap count and residual |
| `transfers.csv` | Decoder edges with their evidence basis, repeated instruction occurrences preserved; internal edges emitted once |
| `anomalies.jsonl` | Invalid inputs, unknown times/order, gaps, decoder residuals and wallets with no observations |
| `sources.jsonl` | Signature, slot, block time and SHA-256 of every selected raw JSON body |
| `wallet_registry.json` | Explicit input attribution evidence, retained privately |
| `manifest.json`, `REPORT.md` | Coverage, code and input fingerprints, configuration, status, limitations and reproduction command |

Amounts remain integer base units. Parquet uses `DECIMAL(38,0)` for scalar integer
columns: a tested `HUGEINT` export instead became a floating-point Parquet value.
Nested token quantities are exact JSON integers. The optional exporter uses the
already installed DuckDB; the core is standard-library-only.

Native SOL, wrapped SOL and token-account rent are separate columns. Their sum
is the observed economic SOL delta. Returning rent is a move between owned
accounts, not profit. Fees on failed transactions remain. Tips are recorded
against the paying transaction, never spread over same-slot trades. Each
multi-mint transaction retains one economic SOL amount rather than copying the
whole amount onto every mint. Technical transfer rows and economic deltas are
alternative views and must not be added together. Fees and tips are already
included in that economic delta; their columns must not be subtracted again.
Token residuals describe a whole transaction and must not be summed across wallets.
Invalid-transaction anomalies cover the entire scanned cache; they are not all
anomalies in the registered wallets' history.

Reconciliation compares actual pre/post snapshots, including each intervening
gap even when positive and negative gaps cancel. Same-slot ordering uses the
stored transaction index. An absent/duplicate index makes the chain indeterminate;
the code does not sort by signature and pretend that is execution order.

The first observed balance is **not** a proven period opening balance. A
gap-free sampled chain can omit round trips or token accounts, so it remains
incomplete without a signature census, token-account coverage and independent
boundary balances. Missing token balance arrays are rejected rather than read
as empty. Unknown creation/closure endpoints quarantine the whole transaction;
its partial token delta is never used. Missing token owners are invalid inputs.
Instruction-versus-balance token residuals are retained explicitly as anomalies.

The manifest includes a length-prefixed SHA-256 over every `(signature,
compressed body)` in the SQLite read snapshot, in signature order. This avoids
claiming a potentially changing SQLite file hash as the snapshot identity.
Raw source hashes are also retained per selected transaction. The original
collection time is null because this cache schema does not record it; the new
analysis timestamp is not presented as the collection timestamp. A trustworthy
collector provenance log can supply collection dates in a later additive pass.

## What remains blocked by missing private evidence

No realized/latent PnL or USD figure is emitted. Missing inputs include the private
wallet registry, complete signature inventory, original private correction
register and Kraken exports. Account completeness, transfer cost-basis carryover,
partial disposals and residual positions must be resolved before computing profit.

Liquidity, slippage, observable drawdown, MFE/MAE and liquidation value need
historical market observations at an adequate resolution. A screenshot or OHLC
high is not an executable price. Deposits are capital movements, not net profit.
Best gain, largest loss/commitment and difficult exits can only be selected after
those distinctions are resolved. No fresh signal validation can use trades that
were already used to choose the rule.

The two interrupted historical reviews (21 corrections and recomputation from
signatures) remain open until their inputs are restored. New reviews of code or
invented fixtures are explicitly not substitutes for those historical reviews.

## Source and licence boundary

Base commit: `b35c4dc20ca83ff0dd8faf2e8bd19fb2c784d59f`. Existing repository code
is reused in place; no external source is copied and no installation script is
executed. The root MIT licence explicitly scopes `code/`; it does not explicitly
grant the same licence to `forensics_v2/`. This addition does not silently expand
that grant. Redistribution licensing for this directory remains an owner decision.
DuckDB is an existing pinned dependency (`forensics_v2/requirements.txt`), used
optionally without copying its source.
