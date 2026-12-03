# ADR 0016: Finite named indexed recursive graphs

Date: 2026-11-02. Status: accepted experimental M1 value extension.

## Context

Transparent aliases cannot represent recursive structures. Direct recursive value
expansion has no finite size; indirection must have its own finite representation.
This distinction is also documented by Rust's E0072 explanation:
https://doc.rust-lang.org/error_codes/E0072.html . No external implementation was copied.
Raw pointer provenance, ownership and native ABI are later contracts, not something
a new type spelling can safely imply.

## Decision

Represent a bounded immutable arena and typed relative indices with a complete finite
named binding. Scoped edge markers refer to that binding; do not hash a cyclic host
object or unfold recursive bodies. Include name+shape+capacity+profile in identity.
Graph-view source sugar expands only finite edge descriptors. Bound shape, bytes,
capacity, width and per-operation work; validate stored edges against live node count.

Use explicit pure operations for empty/length/append/ref/get/set, with independent
Python/Rust source/CIR/execution and positive/negative corpus. Admit computational
values in four profiles without raw memory rights. Reject graph-bearing bounded,
standalone and temporal-memory adapters until their lowering contracts exist.

## Consequences

Lists, trees, sharing and cyclic graphs are executable values with audited budgets.
Tagged variant nodes represent heterogeneous graph alternatives without by-value
recursion. Static arenas need no mandatory GC or external allocator, but no native
lowering is claimed. Indices are deliberately relative positions, not ownership or
provenance capabilities. Names are content-addressed labels, not generative nominal
tokens. There is no deletion/reordering or graph traversal hidden in reference checks.
Guest recursion/explicit stack state machines and unified profile epochs remain their
own M1 evidence; this change alone does not close the milestone or promote M2.
