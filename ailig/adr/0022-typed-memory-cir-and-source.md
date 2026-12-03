# ADR0022: typed memory values require a versioned executor and source

Date: 2026-11-02. Status: implemented candidate; M2 acceptance is separate.

The conformance trace protocol demonstrates private memory authority but is not
a programming-language frontend. Add typed memory bodies/modules/programs 0.4
and an explicit source projection. Preserve closed legacy 0.3 admission and the
141-operation shared freeze. New operations are a separate registry admission.

Reuse the structured control-flow executor through an internal memory adapter,
not fake pure validation or hash-only receipts. Python and Rust independently
derive signatures, validate lexical unsafe flow, execute frames/ownership,
encode storage and generate complete comparable receipts. Public inputs cannot
provide reference handle IDs. Source formatting recompiles to the same CIR.

Use dynamic ownership and loans with explicit borrow/move calls. Reject known
escapes and invalid accesses rather than treating unsafe as a global exemption.
Keep budgets for backing, metadata, source, values and traces independent.
Failure publishes no private execution state. Explicitly exclude host pointers,
native ABI/codegen, allocator ABI, implicit static linear proofs and snapshot
authentication; those require later contracts and evidence.
