# Typed memory execution 0.4

This is the M2 interpreted memory contract. It defines a language subset, not
native ABI, machine code, host pointers, operating-system services or hardware
drivers. Earlier 0.3 bodies retain their closed operation admission unchanged.
The new bodies/modules/programs use `structured-memory-*/0.4` schemas.

## Values and authority

Reference, raw pointer and borrowed slice values are typed runtime values through
parameters, return values, block joins, aggregates and physical storage. Unit is
JSON null and address is an unsigned target-width integer. Slice values contain
pointer and length. Reference and pointer literals carrying handle IDs are
rejected, including entry arguments. `ptr.null`, or the exact source literal
`{"null":true}` in a pointer position, constructs a null pointer without
provenance. Pointer-to-function words may be represented, but calling through
native function pointers belongs to M3. Graph references are relative arena
indices, never pointer authority.

Each execution creates a private Memory context. Handle IDs are deterministic
lookup keys in that context, not secrets, external authentication or permission
to access a host address. Address-to-pointer conversion produces no provenance.
An integer with the same bits cannot recover an allocation. Only existing
provenance may preserve bounds across pointer casts/with-address.

Physical storage uses PHYSICAL_LAYOUT_0_4 and canonical bytes/sidecars.
Graph storage has a four-byte live node count and a fixed-capacity aligned arena
of graph views. Graph-ref storage is a four-byte relative index. Graph edge
validity, padding and inactive arena bytes are checked by decode/re-encode.
No mandatory global allocator exists: stack, static and explicitly supplied
region-bound heap capabilities are separate policies.

## Operations and effects

The executable closed signature tables are `memory_operations_0_4.py` and its
independent Rust counterpart; the registry admission is `structured_memory_0_4`.
Each operation produces exactly one `value` output, including unit results.
Input port names are unique and sorted. Calls use `arg0000`, `arg0001`, etc.

* `const.value`, `const.unit`, `const.address`, `addr.from-u64`, `addr.to-u64`:
  typed constants/conversions. Aggregate constants cannot forge handles.
* `mem.alloc`, `mem.alloc-uninit`, `mem.free`, `mem.static`: explicit allocation
  and static lookup. Allocation metadata includes region, storage, capability
  (null for stack) and representation. Uninitialized allocations return raw
  pointers, not initialized references.
* `ref.load/store/end/field/index/case/reborrow/to-raw`: typed safe views and
  loan operations; field/case metadata is selector. Projections narrow authority.
* `ptr.null/borrow/load/store/cast/with-address/from-address/address/to-reference`:
  raw views. `to-reference` checks region, access, representation, initialization,
  alignment, bounds and live provenance before minting a new loan. Const views
  seal mutability in the private claim, including loaded type-punned words.
* `slice.from-array/index/length`: borrowed buffers with logical extent as well
  as byte bounds, including zero-sized elements and empty one-past slices.
* `unsafe.begin/end`: lexical operation whitelist and nonempty obligations.
* `call.memory`: typed effectful call with explicit `ownership` borrow or move.
  Existing pure/table calls also carry typed memory values where profile permits.

Pure admits immutable static reads and permitted reference projections; it has
no mutable memory effect. Hosted admits checked reference/slice memory. Raw
pointers and `memory.unsafe` require systems/freestanding. Function effects must
cover each operation/callee; `memory.unsafe` implies `memory`. Static signatures
alone never grant allocation/borrow/unsafe authority.

## Ownership, aliases and frames

Allocation results carry dynamic ownership. Borrow-mode calls strip ownership
from incoming views and protect caller loans. Move-mode calls may transfer owned
heap allocations; stack ownership cannot move to another call frame. An owned
heap result can transfer to the caller. `mem.free` requires current ownership,
the complete allocation base, no active child or stored safe references and no
outstanding conflicting loan. Double-free and stale generations fail.

Unreturned owned heap allocations and local stack allocations are dropped on
frame exit. A local stack reference cannot escape in a result or longer-lived
storage. Returning a reborrow transfers its local loan ancestor chain when the
allocation survives. Owned handles may be stored only in stack storage belonging
to the owning frame; owning heap containers are not implicitly implemented.

Unique means exclusive distinct live loans. Aliases to the same lease can exist
and are invalidated dynamically; this is not Rust's static borrow checker or an
implicit optimizer noalias guarantee. Tagged subobject views retain discriminant
guards, so changing a tag invalidates old payload views. Known violations remain
errors inside unsafe; obligations do not prove external hardware correct.

## Control flow, budgets and failures

Structured block graphs and call graphs are acyclic; typed joins and calls are
supported. Existing M1 state-machine/epoch value execution remains a separate
contract, not an implicit memory snapshot restore protocol. Maximum call depth
64, context operations 10000, function declarations 64, types 4096, total blocks
4096 and CIR operations 10000. Program input is bounded to 16 MiB; modules 8 MiB;
source 1 MiB; arguments 64 KiB; modeled live backing/metadata and runtime values
have independent bounded policies. Trace bytes are bounded to 8 MiB in addition
to configured trace/value limits. Type/value structural budgets apply before
recursive work and zero-sized expansion. No host dereference occurs.

Execution publishes a complete hash-bound receipt only on success. Failure
discards its private context and produces no receipt/state; this does not promise
that every embedding Memory method is a general transaction rollback API.
Receipts bind program/module, arguments, result, effects, trace and final memory
state. Historical trace values may mention ended handles for audit, not live
return authority. Hashes provide integrity, not provenance/authentication.
Receipt admission replays the supplied program and compares the entire result.

CLI: `execute-structured-memory-program-0.4 PROGRAM.json` and
`check-structured-memory-execution-receipt-0.4 CHECK.json` (program/receipt,
32 MiB input). Python: `memory_execution_0_4.build_program/execute/validate_receipt`.
Source compilation is specified in G_MEMORY_0_4. These contracts do not close
native ABI/backend/hardware milestones M3–M6.
