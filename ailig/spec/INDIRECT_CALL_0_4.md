# Typed indirect-call tables 0.4

Status: experimental effect-free structured extension in all four profiles; not shared freeze.

`let answer:u64 = call.table double,identity index value` selects one local
function using `index:u32`, then calls it with `value`. Targets are a sorted,
unique immutable list of 1..64 declared functions with exactly equal pure
signatures with AILIG ABI. Zero-argument callees are supported. Result type is the target result.
All targets have bodies in the same linked module. The caller cannot target itself.

CIR uses `op: call.table`, static `callees`, inputs named `arg0000`, `arg0001`,
etc., followed by `selector`, and one `value` output. Ports retain canonical sort
order. Source orders selector before arguments; the frontend resolves port order.
No missing, extra or unknown fields are allowed. An out-of-range selector fails;
there is no fallback or ambient symbol lookup. Only the selected callee executes.
Existing linked receipts include its actual callee path and costs.

Static cycle analysis includes EVERY possible target, including paths not selected
at runtime. Static requirements take component-wise maxima of target requirements;
runtime call depth, operation, trace and live-value budgets still apply. Thus a
cheap selected target does not make an unsafe table statically acceptable.

Python and Rust independently validate, execute, derive requirements and project
source. Tests compare full canonical successful transactions, formatter output,
static requirements and negative type, bounds, table-order and cycle cases.

This is closed-table indirect dispatch, not native function pointers, transferable
function values, closures, recursion or a native ABI. Value admission spans all
four profiles under ADR 0017; targets must remain effect-free AILIG functions.
Temporal memory bindings/schedules explicitly reject tables until dynamic lowering
can validate selected paths. Broader profile headers add no native pointers/effects.
Standalone bodies and bounded source cannot execute module calls. Existing
141-operation four-profile freeze is unchanged.

ADR 0014 additionally bounds every possible linked call path to 64 frames before
execution. Admission is iterative; choosing a shallow target does not exempt a
statically deeper alternative. Stricter runtime depth limits remain effective.
