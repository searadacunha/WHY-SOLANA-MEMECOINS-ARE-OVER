# Group registry: descriptive archive replay

Reference: **2026-12-16T13:55:23Z**, fixed from the local UTC clock before analysis.
This is a new, exploratory inventory, not an amendment to any historical study.
No hypothesis test, performance estimate, calibrated ownership probability or trading signal
will be fitted. Historical reported findings remain reported; recomputed counts describe
the pinned inputs only. No new RPC client or per-worktree credit counter is permitted.

## Scope fixed before producing the tables

Read `forensics_v2` on main `b35c4dc20ca83ff0dd8faf2e8bd19fb2c784d59f` and
`investigations/ansem_network` on `0fe9f55cbf742d5f7f5af027145471c628824332`.
The legacy forensics branch is `b75424bc46e1001a9018509d54bd7cc8275428f4`.
Preserve all old files. Use the existing pure transaction decoder, Python standard
library and Git objects. Do not copy private trades, runtime exports or credentials.

1. Keep Ethena and Ensemble unresolved and separate; resolve ANSEM to its exact
   Solana mint, and distinguish its deployer family, the self-claimed wallet and
   downstream recipients, the December 2024 fleet, services and unrelated traders.
2. Import all wallet rows with their original role and evidence level. Roles are
   historical and do not establish current service operation or common control.
   Apply the dated BY4 amendment as a new role record, preserving the contradiction.
3. Keep the entire published ANSEM graph and all instruction transfers touching
   registry wallets in the three pinned raw archives. Retain signature, instruction
   path, source and event time. Summarized graph edges are not newly verified flows.
   Failed transactions produce no transfer edge. Duplicate signatures must agree;
   missing/null/malformed transactions fail, rather than disappear.
4. Compute 7/30/90-day counts over `[reference - days, reference]`. Count raw
   transaction involvement separately from launch rows in the published table.
   These sources are selected samples, not continuous wallet histories. Zero rows
   means unknown activity. Do not infer creation time from the first observed row,
   or purchases/sales/bridges from transfers or token balance changes.
5. Candidate successors require at least two independent evidence families,
   time order and explicit competing explanations before promotion. An old outflow
   recipient alone stays a follow-up lead. No transitive owner clustering. Services,
   pools, gifts, tips, amounts and shared software never automatically merge groups.
6. Preserve event time and knowledge time separately. Conservatively date this
   registry's knowledge to the actual replay time, not the transaction date or the
   Git commit timestamp. The causal graph at the reference instant is therefore
   empty; future consumers can use the registry only after `available_at`.
7. Record denominators and missing matched controls. Do not turn historical
   heuristics into ground truth. Bundle membership requires an archived membership
   source and bundle ID; slot coincidence or a tip alone never confirms a bundle.

## Validation and return paths

Tests cover case-sensitive keys, unknown activity, inclusive window boundaries,
future knowledge, failed transactions, mismatched and conflicting signatures,
service stop points and absence of owner merging. Rebuild outputs in two fresh
directories and compare bytes. Review evidence claims separately from code checks.

Session 4 receives source-backed paths, with no claim that fungible proceeds can
be assigned across intervening deposits. Session 5 receives dated variables and
an explicit ban on retrospective cluster leakage. Both receive the manifest,
coverage and unresolved status. A collector request remains **not submitted** until
the shared collector queue and global budget including legacy workers are verified.
