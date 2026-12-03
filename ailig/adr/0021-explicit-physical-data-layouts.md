# ADR0021: explicit physical data layouts before reference storage

Date: 2026-11-02. Status: accepted experimental M2 foundation.

The old semantic memory codec handles primitives/arrays/records but does not
specify tagged-union, tuple, reference, or slice storage. M2 needs a single
independently derived data-layout contract before those values can be stored.

Introduce PHYSICAL_LAYOUT_0_4 with explicit target word width, endian and maximum
alignment, normal/packed representations, field offsets, array strides, variant
discriminants and padding. Keep existing memory-0.3 semantics unchanged. Layout
artifacts are validated by rederivation, not trust in a self-supplied hash.

Use bounded checked derivation before allocation and independent Python/Rust
implementations. Reject unknown/uninhabited layouts rather than invent bytes.
Do not interpret the name native as an ABI or physical-backend claim (M3/M4).
Packed placement does not grant an aligned reference or waive borrow rules.

Provenance is separate from a numeric address. Reference/pointer storage will
need typed sidecars tied to live allocations; casting bits alone must not mint
dereference authority. Unsafe may assert explicitly listed external obligations,
but must still reject known lifetime, bounds, alignment and aliasing violations.

Primary research consulted (design comparison, not incorporation of Rust's full
or evolving alias model):
- https://doc.rust-lang.org/stable/reference/behavior-considered-undefined.html
- https://doc.rust-lang.org/stable/core/ptr/fn.with_exposed_provenance.html

This first increment implements layout derivation only. It does not close M2 or
promote reference-pointer-slice in the normative matrix.
