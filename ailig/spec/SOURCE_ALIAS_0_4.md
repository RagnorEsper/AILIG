# Experimental transparent source aliases 0.4

Status: experimental frontend extension; not nominal or recursive type support.

Bounded and structured AILIG-G 0.3 accept module-local declarations after the
profile and before any function: `alias size = u64`. Names obey the existing
lowercase identifier grammar. Primitive/constructor names cannot be shadowed;
duplicate names, by-value cycles and declarations inside/after functions fail.
Forward references between aliases are allowed, and every alias is validated,
including unused ones, using the receiving frontend's supported type grammar.

Aliases are transparent: they resolve to existing canonical structural types,
not distinct runtime identities. Record/variant field names and expression
literals are not rewritten. Recursion through references, nominal identity,
parameterized aliases, exported aliases and cross-module alias imports are not
implemented by this extension. They require separate typed contracts.

At most 64 aliases, source/expanded source at most 1 MiB, expanded individual type
at most 16 KiB, type expansion depth below 128. Limits are checked incrementally
before collecting exponential expansions; the old no-alias path is unchanged.
The structured frontend's minimum-line guard is corrected to seven significant
lines, admitting a valid identity function with a single block and return, both
with aliases and without. Its typed CIR semantics were already expressible.
No implicit allocation or filesystem/process authority is granted to the program.

Python/Rust independently expand and validate aliases before existing CIR
construction. Original line numbers and source hashes remain bound in source maps
and transactions. Canonical formatters retain sorted declarations and emit resolved
body type spellings. If that projection would exceed 1 MiB, they retain the
original alias spellings in a compact projection (ADR0020). Both projections are
idempotent and preserve canonical CIR semantics.
Original spelling remains available through the original source-bound artifacts.

Differential tests cover execution, formatting, forward references, field/name
separation, original line maps, unused invalid definitions, duplicate/reserved
names, cycles, scope escape and expansion limits. No shared-core operation or
descriptor constructor is added, and this does not complete M1.
