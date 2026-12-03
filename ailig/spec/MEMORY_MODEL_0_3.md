# AILIG memory model 0.3

Status: executable foundation and linear temporal lifecycle; control-flow
integration remains incomplete.

`ailig.memory-model/0.3` is the canonical contract joining a target, storage
regions, lexical loans, physical layouts and the explicit unsafe boundary.
It is content-addressed and independent of Python/Rust host representation.

Safe regions are initialized and use one of three closed policies: lexical
stack storage, static-image storage, or capability-backed dynamic heap storage.
Device/external or uninitialized regions are unsafe and exist only in
`systems`/`freestanding`. There is no ambient allocator.

Safe loans are lexical, shared or unique. A contract rejects multiple unique
loans and shared/unique overlap for the same region. Raw access is always marked
unsafe. This declared set remains deliberately conservative.

Layouts declare exact size, power-of-two alignment, target-consistent
endianness and representation. `c` and `packed` representations are explicit
unsafe systems boundaries; semantic layout remains the safe portable default.

Unsafe is never inferred from source text. A contract with unsafe storage must
name operations from the closed unsafe-operation registry. The same rule applies
to raw loans and physical `c`/`packed` layouts even when their region itself is
safe. A temporal raw read/write additionally requires the matching
`pointer-dereference` or device volatile boundary. Later CIR operations must
consume this contract and prove initialization, lifetime and capability
transitions.

## Linear temporal program

`ailig.memory-program/0.3` is the first executable consumer of the contract. It
contains a non-empty, content-addressed linear operation sequence:

- `memory.create` changes a declared region from `absent` to `alive` and derives
  its initialization state from the region contract;
- `memory.borrow` activates one declared loan and checks the currently active
  safe loan set;
- `memory.read` requires an active loan, a live region and initialized storage;
- `memory.write` requires an active `unique` or `raw` loan and initializes the
  region;
- `memory.release-loan` ends a loan permanently;
- `memory.release-region` requires a live lexical/dynamic region with no active
  loans and makes every later access fail.

Every operation identity is unique. Program completion rejects active loans and
live lexical/dynamic regions, making lifetime escape explicit. The deterministic
executor emits `ailig.memory-execution-receipt/0.3`, binding the program hash,
executed trace, read/write counts and final region/loan states.

Python and Rust independently validate and execute the lifecycle. The normative
negative corpus covers uninitialized read, duplicate borrow, shared write,
use-after-release and escaping loans; both implementations reject all five.

## Typed access proof

`ailig.memory-access-plan/0.3` joins one typed module interface to one temporal
memory program without changing either published artifact. It declares the
capacity of every created region and annotates every `memory.read` and
`memory.write`, in program order, with its loan, type identity and byte offset.

Validation requires matching language profiles, a declared type with a physical
layout, exact temporal operation identity/kind/loan, power-of-two alignment and
an overflow-safe `offset + size <= capacity` proof. The plan is read-only and
content-addressed. Python and Rust validate the same artifact independently;
the public composed JSON Schema covers its transport shape.

`ailig.structured-memory-binding/0.3` is the first integration bridge to
structured CIR. It binds every temporal operation, in exact program order, to
one concrete function entry block in a linked structured module. The module and
memory plan must share the identical typed interface. Python/Rust validation
and a composed public Schema reject missing blocks, reordered operations,
interface substitution and incomplete schedules.

The current binding intentionally accepts only one linear entry block. A branch
terminator is rejected because a linear lifecycle is not evidence of correct
state on every path.

## Value execution

`ailig.memory-value-program/0.3` supplies exact initial bytes for every allocated
region and one typed value for every temporal write. Its deterministic executor
supports `bool`, `i32`, `i64` and semantic records composed from those values,
verifies the physical layout size, checks integer width and encodes/decodes with
the declared target endianness.

Semantic record fields begin at their natural AILIG alignment, record alignment
is the maximum field alignment, and final size is rounded to that alignment.
Every padding byte is written as zero and must decode as zero, so neither host
ABI choices nor hidden padding data can affect identity. Field names and values
remain explicit in receipts.

Execution produces `ailig.memory-value-execution-receipt/0.3`, binding all
decoded reads and final region bytes to the value-program identity. Python and
Rust produce byte-equivalent receipts. Initial bytes are explicit rather than
assuming that the abstract `initialized` policy means zero-filled storage.

`ailig.structured-memory-execution-plan/0.3` performs the first executable SSA
composition. It binds every temporal write to the typed return value of the
anchored structured entrypoint, executes the structured module under explicit
limits, verifies the declared write equals that result, then executes physical
memory. Its combined receipt binds both child execution hashes, result, reads
and final bytes. Python and Rust produce the same receipt.

The write source may now also name a concrete output of a pure operation in the
linear entry block. The composer validates function, block, operation, output
and type, deterministically evaluates the pure prefix, and compares that value
to the physical write. `call.pure`, branches and non-entry blocks remain
fail-closed for internal exports until execution-path identity is represented.

An optional `read_targets` mapping makes primitive reads observable by the SSA
program. It must cover every temporal `memory.read` in program order and maps
each read to one unique, type-identical entrypoint parameter. Physical memory is
executed first, decoded values replace the corresponding argument placeholders,
and `read_bindings` in the combined receipt proves the injection. Python and
Rust validate and execute the same composition identically. Multiple reads may
feed distinct parameters in one execution; partial coverage, reordered targets
and duplicate parameter targets are rejected.

A read target may alternatively identify an operation input in a structured
block by function, block, operation and input names. The decoded value overrides
that typed port only for the composite execution; the linked module remains
immutable and content-addressed. The composite plan hash and `read_bindings`
receipt bind the external value and its exact destination.

Direct input targets may reside in a later acyclic block. After structured
execution, the composer requires the trace to contain the exact target function,
block and operation. A syntactically valid target on a path that was not
executed is rejected rather than being reported as consumed.

The same mechanism crosses linked pure calls. A target may identify an input in
a reachable callee body; the override key includes the callee function and the
post-execution trace must prove that exact callee operation ran. Call depth and
all existing linked-execution resource limits remain enforced.

The temporal schedule may be anchored in an entry block that ends in a branch:
all scheduled physical accesses still occur before that terminator. Direct SSA
targets beyond it are path-sensitive at execution time. The positive corpus
proves a selected target and the negative corpus proves that an equally valid
target in the dead branch is rejected in both runtimes.

A memory write sourced from the structured function return is path-sensitive
through branch joins. Edge arguments carry the selected value into a shared
join block; the declared physical write must equal the value returned by the
executed path. A value originating only from the unselected edge is rejected.

## Deliberate remaining limits

- A 0.4 structured schedule derives a linear temporal program from the actually
  executed branch/call trace. Dead-path releases cannot satisfy live-path authority.
  Static join-state proofs and loop/fuel semantics remain future work.
- Multiple safe loan declarations may target one region. Aliasing is checked against
  active temporal state: disjoint unique loans are accepted after release, while a
  second overlapping unique/shared borrow fails at its exact operation.
- Reads and writes have typed primitive/record/array values and offset/range
  proofs. Every allocation is bound to an allocator capability with a unique
  identity, allocator class, byte/count budgets and target-bounded alignment;
  execution receipts prove temporal acquisition and revocation. One capability
  may fund multiple regions under one identical definition; aggregate count and
  bytes of simultaneously live regions must remain within its budgets. A
  release revokes the regional authority and returns its budget for a later
  allocation. Physical allocator effects remain.
- The 0.4 temporal schedule interleaves lifecycle operations at arbitrary structured
  operation/terminator events across branches and calls. The typed byte access plan
  remains a separate composition: reads may target SSA ports and writes may source
  executed returns/outputs, but byte access and lifecycle scheduling are not yet one
  unified artifact.

`ailig.structured-memory-unified-plan/0.4` now derives the typed access/value program
from exactly those selected lifecycle operations. Dead-path allocations/accesses do
not reach physical execution; live accesses are revalidated for bounds, layout,
capability budgets and value encoding before bytes change. SSA read/write binding is
the remaining split.
- Primitive values, fixed arrays and semantic records have executable byte
  semantics; capability-backed heap mutation and pointers remain unimplemented.
- Promotion therefore keeps the `memory-model` blocker until the temporal
  semantics are integrated into typed structured functions and the extended
  negative corpus proves range, escape and unsafe boundaries.
