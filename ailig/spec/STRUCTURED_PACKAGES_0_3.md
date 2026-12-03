# Structured packages and typed imports 0.3

An import has the canonical source form `import package.function(parameters) -> result`.
The package name must occur in the offline lock, its resolved runtime artifact must match
the locked identity, the function must be exported, and the declared signature must
equal the artifact signature structurally.

Linking qualifies every dependency function as `package.function`, rewrites internal
pure calls, unions content-addressed type descriptors, rebinds every body to one expanded
interface, recalculates identities and runs the ordinary structured linked validator.
Temporary bodies used to type-check the root source are never present in the output.
The link artifact binds original source bytes, lock, import lines, package identities and
the final linked module. Resolution has no network or path fallback.

Python and Rust independently perform the complete algorithm and must emit identical
link artifacts. The full dependency call closure is included: private callees are
qualified and rewritten even though only declared exports may be imported by a root.

The total link outcome binds supplied source, lock and resolved package inventory. It
returns either the complete link artifact or a stable phase/code for invalid lock,
inventory, identity, export, signature, symbol collision or link failure. Two locked
packages compose deterministically in one root (`double` then `increment` yields 43).

The locked project build binds the root manifest and exact source to the package lock,
link artifact, entrypoint and execution limits. Declarative tests execute only this
linked result. Python/Rust build and report equality is required; a lock issued for a
different root manifest is rejected before linking.
