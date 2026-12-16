# Additive integrity check for the unchanged registry utility

Date: 16 December 2026. `resultats_vus: non` for this study at writing.

Blind review found that the copied registry utility can absorb errors when
writing/reading its external witness and can accept an old witness after an
append. No actual witness failure has been observed. Preserve the frozen utility.

Add read-only `code/verify_witness.py`: missing/unreadable/invalid witness fails,
and both the row count and SHA-256 head must match the complete current ledger.
Run it after every original calculation/ledger append and before claiming final
integrity. Tests cover a correct, stale and damaged witness. This check is not
run on reproduction copies, which intentionally append no registry rows.

This changes no statistical method or outcome and performs no witness repair.
It closes the delivery gate if the external copy is stale, rather than relying
on the inherited writer's return status. A future general fix to the shared
utility is outside this repository's scope. Persistent automatic integrity
monitoring is not claimed.
