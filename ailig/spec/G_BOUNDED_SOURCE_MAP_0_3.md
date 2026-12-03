# AILIG-G bounded source map 0.3

Status: implemented and parity-tested in Python and Rust.

The source map binds the exact UTF-8 source bytes and the compiled typed-module
identity to every SSA operation. `source_name` is a normalized logical path; it is
metadata and does not grant filesystem authority. Each operation, including the
synthetic `return`, appears exactly once with one-based line and half-open columns.

The map is derived only after recompiling the source. A supplied interface or body
set must equal that compilation. `source_map_sha256` is the canonical hash of every
field except itself. Validation recompiles and reconstructs the complete object;
changing source bytes, locations, CIR, path, or identity fails closed.

