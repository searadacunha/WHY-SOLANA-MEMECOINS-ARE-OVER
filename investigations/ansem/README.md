# ANSEM — launch mechanics and funding network

A compact companion to the [existing ANSEM investigation](https://github.com/searadacunha/WHY-SOLANA-MEMECOINS-ARE-OVER/tree/ansem-network/investigations/ansem_network). The subject is the token and its launch infrastructure, not an allegation about the person whose name it uses.

## 30 November 2026 — audit update

**Status: preliminary replication; additional raw evidence must be archived before this update is treated as a fully reproducible result.**

- Mint: `9cRCn9rGT8V2imeM2BaKs13yhMEais3ruM3rPvTGpump`.
- Creation: 16 June 2026, 21:05:48 UTC, slot 426930467.
- The [creation transaction](https://solscan.io/tx/4LteGjWEqA5RZ3EAgQMsw2pgNNnWs7ceKFebkkDSaah6uyYT91Vp8NQLNaRe2rytnSaDHCjoaMeiBnN1SgWQYc2u) is reported by the follow-up audit to put exactly 84,740,740,739 lamports into the bonding curve, consistent with the earlier branch's block reconstruction. Two buyers completed the curve in the creation slot. This does not meet the four-buyer group-snipe detector's definition, and same-slot activity alone does not establish a Jito bundle.
- The earlier investigation reports a 79.23 SOL funding burst and a recurrent financial network around the deployer. The new local audit reports 27 same-slot sweeps into a recurring collector. The aggregate remains provisional until transaction-level evidence and sampling rules are archived here; it does not establish common beneficial ownership.
- One subsequent runtime check reports a successful native-SOL transfer of 21.91 SOL on 17 October 2026, 12:01:12 UTC, slot 458029083, with 9,500 lamports in fees and zero residual. [Public transaction reference](https://solscan.io/tx/39puE4gSG3v2KJVfAS4UFYrTExesmsfnsC7Q1qwNpmuYivNQaQGbjhg7FtQfVJg4RBqBKXMPn5NaAeSBxjmLCAnj). This is an example of a financial edge, not proof of an operator's identity or of continuity with 2024.
- The follow-up reports no discriminating connection to the tested 2024 split-funding, DARK MAGA or 2026 comparison cohorts after filtering shared services and unsolicited transfers. Coverage remains incomplete, including two high-activity histories and two DARK MAGA targets. This negative result is scoped, not a universal absence claim.

## 30 November 2026 — ANSEM as an intermediate quote asset

**Status: supported for three transaction pairs by local cached-transaction replay (cycles 4–5); not an independent RPC replication.**

On 8 November 2026 the same signing wallet and fee payer executed three AMM purchases of ANSEM, each followed by a creation transaction that debited exactly the amount of ANSEM just acquired. Cycle 5 decoded all six transactions: `buy_exact_quote_in` followed by `create_v2` and `buy_exact_quote_in_v3`. All six reported zero native-balance residuals in cycle 4. The following table uses integer units (ANSEM has six decimals); SOL amounts are the signing wallet's negative native balance deltas in the purchase transactions, inclusive of fees and other native debits.

| Launch | ANSEM base units acquired and subsequently debited | Purchase debit (lamports) | Purchase / creation slots | Public transaction references |
|---|---:|---:|---|---|
| Hobbes | 231442748187 | 121401593741 | 466962474 / 466962476 | [Buy](https://solscan.io/tx/4ju3sB4zmA35YWjDHd52qRq7Ppj6JUhJBe7S5KMA8MiZTGKUzHFG4V8s59Bby3hNqtwwDXXkUijwEt5HWPuoHRHb) / [Create](https://solscan.io/tx/fAYrjfuU4CXwLDgK4n3c4hB2qE2XrDfREAqGBMaojPQc5XjBb3xcPzTU7nRyb1mxiwP6rUvBFfBM4EPXCR9vX6e) |
| manlet | 201991198324 | 112454285563 | 466970842 / 466970843 | [Buy](https://solscan.io/tx/4nuxbkTLXAJGPrQu72dwekvHQhu1xjjsbueEEEmbZSKeQr4idAyAxrURkCNZikzaFTT2nJy7AffE5XBJNM3Ma2bC) / [Create](https://solscan.io/tx/4tABx6NLW8yNgtFYWnCLTY8wiKwuQdsdkyNLNCRQFxKbHHPyYRV1ksTsbZ2QngxuNGqykeajATP65SyG4VWwnmyZ) |
| SLINGOOR | 174544556078 | 115365457176 | 466997874 / 466997880 | [Buy](https://solscan.io/tx/2MjVk28kVJkvihq6GVEg9JZUUpCotAMyHqjDbV9PEx7hmXgBZLWQV8JUe6MvX1vY83uanbuwqdUeNjyMqosEwBoz) / [Create](https://solscan.io/tx/2TpHy4m3EjV5BrYi3vpwbB9oh5SgpKwpzYtE3GtTMRvtREJknpxUbdsM3UXtBxyidtx9jrbTgc5njz48SqVA6qgQ) |
| Total | 607978502589 | 349221336480 | — | — |

The exact matched quantities, same signer and one-to-six-slot spacing support use of ANSEM as a launch quote asset in these three selected cases. They do not prove a bundle, identify a person, establish a population-wide pattern or quantify realized profit. The decoded trade events report 793100000000000 base units of each new mint; that event field is not the final net token balance, which differs in the balance-delta output. The decoder also reports an unrecognized event for each creation. Full exit flows and residual positions remain unverified.

Audit provenance: local results `R-9fd9ef579cc299a77d0a9eaa` and `R-09a1e1e3437744a4cd94fab7`. Cycle 5 reported a matching SHA-256 for the archived cycle-4 result (`330fc3be00f04bfdcc6ceb847e77db7e097cbdf6c285e900cffb37cdb3bf8948`). This verifies local archive consistency, not independent chain authenticity. Raw cached transaction bodies are not included in this update; the six public transaction signatures above permit independent retrieval and replay.

## Publication criteria

Only material findings, corrections and well-defined negative results will be added. Each new claim should provide public transaction signatures, exact units, scope, reproducible checks and competing explanations. Raw data and execution logs must be sanitized before publication. Shared custodial services are tracing boundaries; matching amounts, token gifts, and fee designations do not establish consent, identity or common ownership. No claim of personal involvement or market-wide control is supported here.

The original root README and previous research remain unchanged.
