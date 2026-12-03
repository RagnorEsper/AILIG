# Provenance memory authority 0.4 — foundation in progress

Status: independent Python/Rust contexts with complete trace-receipt parity;
typed source/CIR integration and full language admission remain pending. This
document does not close M2 or promote the normative reference-pointer-slice gap.

Memory accepts a validated memory-model-0.3 with empty static loan/layout tables.
It derives dynamic loans and physical-layout-0.4 artifacts. Regions remain explicit
stack/static/heap/device policies; no host pointer is ever dereferenced. Heap and
external allocations require embedding-supplied region-bound allocation caps.
Stack allocation needs no heap allocator. Device memory is modeled only, not MMIO.

Opaque values contain exactly id/address. IDs are minted by the context and bind
immutable claims in its handle table: allocation identity/generation, target
space, byte offset/bounds, pointee type identity, mutability, loan and kind of
authority. Pointee types are interned. Altering numeric address bits, an unknown
ID, a wrong pointee type or a stale allocation generation cannot authorize access.
Safe references require live initialized valid typed contents and active loans.
Raw pointers may remain stored after their allocation dies; dereference traps.
Numeric-address casts mint no allocation provenance even inside unsafe regions.

Safe shared loans may overlap; unique loans conflict with other overlapping loans.
Reborrows narrow to valid typed subobjects and suspend conflicting parent access.
Disjoint subobject reborrows can coexist. End rejects active children, a protected
call parameter, a loan owned by another frame, or safe handles still stored in
live memory. Raw handles cannot end the safe borrow from which they were derived.
The current model is sequential; M5 defines concurrency and hardware ordering.

Read/write checks include target alignment/width/space, live generation, typed
pointee identity, bounds, initialization and loan access. Writes preserve codec
relocations and remove sidecars overlapped by byte writes. Safe reference storage
must not extend a stack allocation or loan beyond its scope, including initial
values. Static storage cannot retain a nonstatic safe reference.

Calls have explicit frames. Passed safe loans are protected until return. Returning
a frame-local safe reference fails; returning a reborrow of longer-lived storage
transfers its local parent chain to the caller. Other local loans end and local
backing storage is released. Raw escape does not extend a stack allocation's life.
Source/CIR must enforce these boundaries automatically before this becomes a
language execution contract; invocation of either embedding API is currently a
foundation witness rather than that integration.

Unsafe scopes are lexical to the current frame, limited to model-admitted memory
operations and nonempty explicit obligation descriptions. Known invalid modeled
accesses still fail. Such descriptions do not prove preconditions of external
hardware and grant no host authority. Packed roots require unsafe and cannot
automatically form aligned safe references.

Bootstrap bounds: 1 MiB live backing bytes, 1 MiB live layout metadata, 1 MiB
interned handle types, 128 allocation identities, 4096 handles, 1024 loans/frame
identities, depth 64, 10000 context operations and 8 MiB snapshot wire size.
Freed bytes, initialization masks, relocations and expanded layout metadata are
released; generation and compact layout identity remain. Snapshots are detached
hash-bound audit data; restore/checkpoint authenticity is not implemented here.

Borrowed slices retain a minted logical element extent as well as byte bounds.
Thus zero-sized elements cannot expand an authorized slice just because the
byte extent stays zero. Slice-of-array indexing follows the outer slice extent.
Tagged case projections bind guards to the original discriminant; changing the
tag invalidates access through an old projected handle. Empty one-past slices
are admitted but cannot be indexed.

Handle type-table and handle-count admission is checked before a successful
operation charges work or publishes a loan. Metadata limits are independent of
the amount of live byte storage. This includes large pointee casts which do not
allocate their pointees.

The typed source/CIR integration, ownership, calls/joins and borrowed buffers
are specified in MEMORY_EXECUTION_0_4 and G_MEMORY_0_4. Complete-language
acceptance remains governed by docs/AILIG_M2_ACCEPTANCE.json; a trace pass alone
is insufficient. Failure discards private execution state, not a general
transactional rollback promise for each embedding method.
Implementations: provenance_memory_0_4.py and independent Rust module of that
name. Tests: test_provenance_memory_0_4.py and test_provenance_trace_0_4.py.

## Bounded conformance trace driver

`execute-provenance-memory-trace-0.4 REQUEST.json` accepts exactly memory,
capabilities and events, bounded to 8 MiB wire and 1..1000 events. Each event has
a closed set of fields; unknown opcodes/members and duplicate live result names
are rejected. Event names are a conformance protocol, not newly admitted AILIG
structured opcodes. A private context is created for each trace. Failure returns
no receipt/state, even after earlier events succeeded.

The driver exercises allocate/allocate-register, borrow/end-borrow, read,
write/write-register, free, field/index/case, reborrow, slice/slice-index,
raw/to-raw/cast/offset/from-address, unsafe-enter/leave, frame-enter/leave and drop.
Names of handles reference prior result registers. Raw input values are fixture
data supplied by the embedding test: this is not permission for future AILIG
source to forge a reference literal or guess an unpassed handle ID.

Live register values are bounded to 1 MiB. Drop releases the register, not its
loan/allocation. The audit receipt binds the full request's trace_sha256, model
hash, detached complete final state, sorted register values and receipt hash.
Registers may contain historical ended handles for audit; they are not all live
program return values. Snapshot/receipt hashes provide integrity, not authority.
Receipt admission must replay the supplied trace and compare the full result.
`check-provenance-memory-receipt-0.4 CHECK.json` takes exactly trace/receipt and
does that independent replay; its bounded input is 24 MiB to cover a trace plus
its state/register audit payload. A rehashed change to a counter still fails.
