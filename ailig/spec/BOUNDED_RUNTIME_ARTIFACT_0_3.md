# Bounded runtime artifact 0.3

Status: implemented and independently executable in Python and Rust.

The artifact is derived from a fully validated bounded project build, but contains
neither source text, filesystem roots nor content-store references. It retains only
project/source identities, the declared entrypoint and resource budget, typed CIR and
a location/provenance map. It can therefore be copied as one JSON file and executed
without the original project tree, compiler input or package store.

Standalone validation checks the interface and every function body, exact body
inventory, embedded-interface equality, entrypoint presence, source-map identity and
one-to-one operation coverage, provenance links, resource policy and the artifact's
canonical identity. Validation never claims that source can be reconstructed; the
source hash is evidence of origin, while executable meaning is carried by validated
CIR. Any CIR, map, policy or identity mutation fails closed.

Python and Rust independently derive the same artifact and execution outcome. This
is the first AILIG 0.3 distribution unit that does not need source or a store at run
time. Signing, target-specific lowering and dependency bundles remain later gates.

