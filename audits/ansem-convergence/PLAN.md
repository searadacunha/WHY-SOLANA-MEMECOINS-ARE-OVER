# ANSEM convergence: supplemental exploratory replay

Run `ansem-convergence-20261216`, schema 1. Written after reading the historical
reports and the November cache summaries. This is a descriptive, selected-case
audit, not a new confirmatory test or an amendment to a historical protocol.
No significance test, population rate, common-owner score or trading signal.

## Scope and selection

Preserve all historical files. Base: PR #28 at
`2469815b52c27fe6e97e6f9d14350b8add99d87f`; ANSEM evidence at
`0fe9f55cbf742d5f7f5af027145471c628824332`.

Reuse the existing decoder and Ed25519 verifier. Select the ten senders in the
documented 2026-06-16 21:01:38 funding burst, the deployer, and the publicly
claimed recipient. Read every cached raw transaction mentioning one of those
keys on 16 June UTC, without imposing a transaction cap. Retain all instructions
of selected transactions. Missing pages or bodies remain missing; neither an
empty selection nor a min/max timestamp certifies complete history. The seed
list is selected with hindsight and cannot measure prevalence or rarity.

Read the pinned public key transactions as separate positive/negative controls:
launch, unsolicited gift, failed fee-setting, signed family flows, and the
permanent-delegate transfer. Review the archived public posts, including author,
ID-derived time, capture time and expanded profile link. Attempt a live read;
an unavailable original does not become a fresh verification through a mirror.
Ethena and Ensemble are unresolved until an exact address or user clarification
exists. Never fuzzy-match, lower-case, or complete a Solana address from a prefix.

## Rules before replay

- Verify every required signature; hash all input bytes. Fail on malformed or
  conflicting transaction identities. Preserve provider metadata separately:
  Ed25519 does not authenticate execution, ALT resolution, inclusion or finality.
- Ledger = instruction-level System/SPL transfers only, with exact integer
  quantities, transaction/path, slot, UTC, fee payer, signers, authority, token
  account and owner. No net-derived synthetic edge. Failed transactions emit no
  economic transfer. Mark unresolved authority explicitly.
- Same recipient establishes convergence only. Exclude confirmed services,
  pools, fee accounts and tips from control claims. Behavioural classifications
  have a dated scope; amendment 14 supersedes the older BY4 table in April 2026.
- A source token owner not signing does not authorize the transfer. Read the
  instruction authority separately. A permanent delegate can move that balance.
- Check temporal order before considering proceeds. With incomplete history or
  mixed balances use a lower attributable bound of zero and an upper bound no
  greater than the smaller observed source receipt and destination payment.
  This bound is conditional on the observed path, not unique lamport tracing.
- Re-run PR #28's public signature/bridge checks. Bridge conclusions require an
  exact order/message and paired receipts; amount/time only gives a candidate.
  Retain all custodial breaks. No new bridge path is inferred from address overlap.
- Keep per-group convergence, cross-group convergence, common control, public
  wallet claim, and creation/community takeover as separate propositions.

## Deliverables and gates

Add only this directory and the small replay under `code/`. Tests must cover
failed transactions, missing metadata, duplicate/conflicting captures, token
owner versus authority, equal-slot order ambiguity, and incomplete-history bounds.
Audit code independently, then re-run from a fresh output directory and compare
deterministic artifacts. Publish only public-chain fixtures and aggregate findings;
no personal exports, secret endpoints, or private runtime results.

Record source hashes, code SHA, coverage, acquisition time, source collection
time (null if unavailable), configuration, reproduction command, costs and a
prioritized collection request. No RPC client, counter, daemon or background
worker is added. Until one shared collector and its global budget are verified,
the new RPC budget is zero. No merge or deployment.

## CI integration note, 16 December 2026

The initial entry point under `code/` conflicts with that directory's existing
stdlib-only measurement boundary. It is relocated to this audit's `replay.py`;
its repository-root calculation and test import are adjusted. CI explicitly
installs the pinned cryptography dependency and compares the six regenerated
artifacts with the original hashes. The original execution records remain
unchanged. This is a packaging correction, not a change to the selected cases,
transfer rules, bounds or verdicts.
