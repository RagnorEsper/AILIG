# AILIG functions and scopes 0.2

Status: bootstrap normative subset.

## Function identity

A semantic module contains a non-empty, lexically sorted set of uniquely named
functions and at least one exported function. Each function declares an ordered,
typed parameter list, one result type and an ordered SSA operation body.

Function signatures are part of the typed module interface. Bodies are separate
content-addressed documents linked to that exact interface. Emission is atomic:
failure in any function prevents publication of the interface and every body.

The conformance interchange document is version-neutral input to the semantic
decoder, not executable CIR. Independent implementations must decode it, validate
the semantic module and emit byte-equivalent canonical CIR documents.

## Local namespace

- Parameters are immutable and addressed as `param:<name>`.
- Operation identifiers are local to their function.
- Parameter names and operation identifiers cannot collide in one function.
- A local operation name may be reused by another function without ambiguity.
- An operation may reference only a parameter or an earlier operation in its
  own function. Cross-function SSA references are invalid.
- Every function has exactly one terminal `result.return`; its value must match
  the declared result type.

## Deliberate boundary

Function calls are not part of this subset. A call opcode will be introduced only
with a specified calling convention, effect propagation, recursion policy and
failure semantics. Until then, functions provide stable identities, interfaces
and isolated compilation units without pretending that interprocedural behavior
is already defined.
