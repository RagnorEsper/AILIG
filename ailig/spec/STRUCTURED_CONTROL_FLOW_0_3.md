# AILIG structured control flow 0.3

Status: design candidate; implementation and normative corpus are required before
promotion.

## Objective

Add conditional execution without making meaning depend on source order, host
exceptions or an implicit program counter. Version 0.3 remains pure, finite and
statically bounded. Loops, recursion, effects and exceptional edges are excluded.

## Function body

A 0.3 body contains a non-empty, name-sorted `blocks` array and an `entry_block`.
Block identities are local to one function. Every block contains:

- typed immutable block parameters;
- a topologically ordered list of existing pure operations;
- exactly one terminator.

The executable bootstrap first proved passage blocks and now accepts block-local
`const.int`, `const.bool`, arithmetic, comparison, `value.select` and
`call.pure` operations. Sources are limited to the block parameters and earlier
outputs in that block. A call must match a declared function signature exactly.
Standalone body execution rejects calls because it cannot prove that the callee
implementation is the one described by the interface.

`ailig.structured-linked-module/0.3` is the minimum closed unit for calls. Its
body array follows canonical interface declaration order, covers every declared
function exactly once and permits entrypoints only among exported functions.
Every callee must have a body in the same module. Direct and indirect recursion
are rejected, preserving the finite DAG execution model. The Python linked
executor traverses calls and each callee's selected block path. Its receipt binds
the linked-module identity, exported entrypoint, typed arguments, result and
fully function-qualified trace. Standalone execution continues to fail closed
on calls.

Linked static analysis derives five exact maxima per exported entrypoint:
call depth, operations, trace entries, entry argument bytes and peak live bytes.
At a call, the caller's current block frame remains live while the complete
callee peak is added; after return, the call output joins the caller frame.
Control-flow edges release the source block before acquiring target parameters.
The corresponding content-addressed limits are enforced during execution with
stable exhaustion codes for all five dimensions. Python and Rust independently
link, derive costs, enforce limits and emit byte-identical successful receipts;
all five one-below failures also share the same stable code.

The entry block parameters are the function parameters. Other block parameters
replace implicit phi nodes: every predecessor supplies one typed argument for
each parameter. This keeps joins explicit and makes dataflow convenient for
machine generation and validation.

## Terminators

`return` supplies exactly one value matching the function result.

`jump` names one later block and supplies its complete argument list.

`branch` consumes one `bool`, names distinct `true_block` and `false_block`
targets, and supplies a complete argument list for each target. Only the selected
edge is evaluated and traced.

Targets MUST be in the same function. The block graph MUST be acyclic and every
block MUST be reachable from the entry. Edges MUST reference parameters or values
available in the terminating block. Argument count and type equality are exact;
there are no implicit conversions.

## Canonical identity

Canonical bodies include the complete block graph, typed edges and terminators.
Map keys are sorted by canonical JSON; arrays preserve semantic order. Friendly
labels, source locations and host diagnostics do not enter semantic identity.

## Execution trace

The trace records only operations actually executed, qualified by
`function/block/operation`. It then records the selected terminator edge. Dead
branches produce neither operations nor effects. Equal input, module and limits
therefore produce byte-identical receipts across conforming runtimes.

## Static requirements

For an acyclic graph, requirements are exact:

- operations and trace are the maximum weighted entry-to-return path;
- live bytes include the current block parameters and produced SSA values;
- an edge atomically releases the source block and acquires the target parameters;
- calls retain the caller frame as specified by linked execution 0.2;
- argument bytes remain the entry function parameter width.

The analyzer MUST reject cycles instead of estimating them. A future loop version
will require explicit iteration/fuel contracts.

The executable requirements artifact is
`ailig.structured-execution-requirements/0.3`. It binds the body identity and the
four exact values above with `requirements_sha256`.

Bounded execution consumes `ailig.structured-execution-limits/0.3` with the same
four dimensions. Exceeding them produces stable codes
`operation_budget_exceeded`, `trace_budget_exceeded`,
`argument_bytes_exceeded` or `live_value_bytes_exceeded`.

`ailig.structured-execution-outcome/0.3` binds the supplied body, arguments and
limits. Success contains only the canonical receipt. Failure contains only a
stable `phase/code`: invalid body, invalid arguments, arithmetic overflow or one
of the four resource limits. Host text and stack traces never enter identity.

## Initial normative corpus

The promotion corpus must cover true/false selection, a diamond join with block
parameters, nested branches, dead-branch overflow, calls from one branch, exact
requirements, type/count/target failures, unreachable blocks and cycles. Python
and Rust must emit, validate, execute and hash every case identically.

The first opcode corpus deterministically generates eight uniquely addressed
bodies covering every currently admitted local opcode. Python/Rust receipts are
identical and each case also checks exact path requirements.

The graph corpus adds a jump chain, both sides of a parameterized diamond and
both outer paths of a nested branch. It checks the exact selected block sequence,
value transfer through joins and worst-path requirements in both runtimes.

Seeded coverage uses a fixed 32-bit LCG (`1664525*x + 1013904223`) rather than a
host random library. A forward spine guarantees reachability; optional forward
branches create reproducible DAGs. Invalid derivatives inject a cycle, mistyped
edge or unreachable block without nondeterministic shrinking.

The pinned property campaign covers 24 unique sizes from 3 through 26 nodes,
48 executions and three minimal negative documents. Its canonical identity is
`2ac3d074d194700de93b10331d5374292957356f555df7df660ee02dee4b20d7`.

Promotion uses a separate 0.3 gate and never inflates the CIR 0.2 baseline.
Distinct bodies, not paths, count toward semantic coverage. The current measured
state is 35/100 semantic bodies and 24/1000 seeded bodies, so the candidate
remains blocked even though opcode, terminator and failure-code coverage is full.

## Reference linked-call resource policy (2026-11-02)

ADR 0014 applies iterative cycle/depth admission to structured linked modules.
All possible direct/table paths, including unexported functions, must fit 64 call
frames (root included). Larger acyclic modules are rejected before requirement
analysis/execution. Runtime caller budgets may be stricter. This is a bootstrap
interpreter policy, not native stack semantics or support for recursive calls.
