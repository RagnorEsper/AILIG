# Named recursive indexed graphs 0.4

Status: experimental structured-linked value extension in all four profiles.
No native pointer ABI, temporal-memory lowering or shared-freeze promotion.

## Source and finite identity

```
alias nodes = graph<4,node,record<next:option<edge>,value:u64>>
alias cursor = graphref<nodes>
alias view = graphview<nodes>
```

The graph name in `graph<CAPACITY,NAME,BODY>` is an opaque identifier, never an
alias reference. This permits an alias and binding to share the same spelling.
`edge` is scoped to BODY and denotes a relative index to another node of that
binding. It cannot occur as an ordinary type or escape an unused alias. Nested
graph bindings in BODY are rejected. `graphref` and `graphview` also accept the
three explicit binding arguments. `graphview` expands to BODY with each scoped
edge replaced by a complete finite `graph-ref` descriptor.

CIR `graph` and `graph-ref` descriptors have exactly kind, name, capacity and body.
The binding body contains finite `graph-edge` symbols, not infinitely expanded
self references. Identity includes the complete binding name, body, capacity and
outer profile. It is content identity, not generative module-local nominality:
identical bindings in different modules can intentionally share identity. Different
names/shapes/capacities/profiles cannot be implicitly mixed. Aliases remain transparent.
Types are validated before hashing, including rejection of cyclic Python host objects.

BODY is a record or tagged variant composed of supported fixed-width primitives,
bounded bytes/strings, arrays, tuples, records, variants, options/results and scoped
edges. Policies: capacity 1..64 nodes; body <=128 type nodes, nesting <=16, <=16
syntactic edge positions, arrays <=256 elements, canonical BODY <=4096 bytes and
semantic node-view width <=1024 bytes. Other raw references, pointers, functions,
nested graph bindings and unknown constructors fail closed. Empty variants remain
uninhabited views, so a graph of them can be empty but cannot contain an invalid case.

## Runtime values and operations

Graph: `{nodes:[NODE_VIEW,...]}`. Reference: `{index:N}` with integer 0<=N<capacity;
booleans are not indices. Validate each stored node/view and check every active edge
against the actual node count. Shared nodes and cycles are valid and are not walked
recursively through references. Host JSON remains a finite tree containing indices.
An absent reference is rejected when used. A standalone reference does not assert
that its index exists in any particular graph value.

Source operands use these port orders; all CIR outputs are named `value`:

| Operation | Inputs | Output |
|---|---|---|
| graph.empty | none | empty graph |
| graph.length | graph | u32 current node count |
| graph.append | graph,node | graph with one appended view |
| graph.ref | graph,index:u32 | checked graph-ref |
| graph.get | graph,reference | node view |
| graph.set | graph,node,reference | graph with replaced view |

The exact binding and expanded node-view types are required. Capacity, ref existence
and stored-edge checks apply before publishing a result. Append validates after
adding the new node, so a self edge is representable without recursive host data.
Set/append return immutable copies; they do not mutate input arguments. Reference
indices are RELATIVE POSITIONS, not authority, provenance pointers, ownership or
memory capabilities. A reference applied to another graph of the identical binding
selects that graph's position by design. Removing/reordering nodes is not provided.

Semantic budget width is 4+capacity*view_width for graph, 4 for graph-ref; view edges
cost 4 bytes. This accounting is target-independent and is not native layout/ABI.
No allocator, garbage collector or OS is implicit in the semantics. A future static
arena lowering is possible but not delivered here.

## Execution, projections and boundaries

Independent Python/Rust support structured source, linked CIR/runtime, requirements,
formatter/source maps and four-profile value embedding. Standalone/bounded executors
and temporal memory bindings/schedules explicitly reject graph-bearing interfaces
until they have matching lowering contracts; this includes unused/nested graph types.
Graph names cannot spoof primitive types, e.g. a graph called i64 is not integer data.
The 141-operation freeze is unchanged. The two constructors and six operations are
experimental registry declarations, excluded from old and current freeze partitions.

Examples: recursive_graph_cycle.ailig constructs and reads a cycle; the epoch source
recursive_graph_walk.ailig traverses a list and accumulates its values across yields.
Corpus compares full transactions, four-profile compilation/runtime, requirements,
formatter/maps, record and variant graphs with sharing/cycles, invalid refs/types,
immutable failure, limits, unsupported boundaries and cooperative cycle cancellation.
This supplies typed recursive data through explicit indexed indirection; it does not
implement arbitrary recursive calls or complete M2 reference/pointer semantics.
