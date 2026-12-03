# Explicit source state machines and stacks 0.4

Status: executable experimental M1 control alternative, in all four value profiles.
This is the documented alternative to recursive source calls/native stack ABI in M1.
It preserves acyclic bounded bodies and does not require a lifetime fuel counter.

## Control representation

A source `epoch PREDICATE STEP state PARAMETER fuel N` compiles a typed state
transition system. Predicate decides whether to continue; a step returns the same
state type. Immutable parameters can carry external inputs. A state may contain
records/variants, counters, graph arenas, typed indices and explicit continuation
labels. Each step's own CFG/call graph remains acyclic and budget checked.

A loop backedge becomes a returned state that selects the next transition. Nested
loops keep their counters/phase in state. A function invocation that needs recursive
activation can push a typed frame (parameters, saved locals and continuation tag)
into an indexed arena and return the next state. Return selects a parent frame,
restores its continuation and updates the accumulator/result. A tagged variant can
encode different activation/node shapes in one finite binding. This is explicit
programming, not an automatic transformation of arbitrary existing functions.

For the supported value shapes, this provides data-dependent repeated control and
an explicit bounded activation stack without recursive host calls. Different arena
partitions/representations must be designed explicitly; no universal compiler
lowering, termination proof, unbounded storage or arbitrary-data recursion is claimed.

## Executable witnesses

`examples/explicit_stack_factorial.ailig` implements recursive-style descent and
unwinding with a typed parent-linked activation arena. Descent pushes n and its
parent, then n-1. At the base case the direction changes; unwind pops a logical
activation and performs checked multiplication. The final parent is none and the
stop flag completes execution. For n=5 it uses four frames and nine transitions,
spanning five epochs with fuel 2, and returns 120. n=0/1 return 1. Frames remain in
the immutable arena after logical pop; capacity is explicit, not silently freed.
Reusable fixed slots can be represented with graph.set plus explicit slot state;
this witness intentionally uses one arena per invocation.

`examples/nested_loop_machine.ailig` encodes two nested loops with i/j/total and
invariant row/column bounds. An inner transition accumulates i+j and advances j;
an outer transition advances i and resets j. A 3x4 grid uses 15 transitions and
returns 30; zero rows or columns complete correctly. Both examples are real source
compiled into CIR, formatted/mapped and executed by independent runtimes.

## Resource and failure semantics

- Ordinary linked calls have maximum possible depth 64 (ADR 0014), including table
  alternatives; the caller can impose a smaller limit. Recursive call edges fail.
- Explicit graph frames have declared capacity <=64 and binding/node width limits
  (RECURSIVE_GRAPH_0_4). Each program may choose a stricter capacity, e.g. 16.
- Epoch calls have fuel <=64 and the separate depth/work/trace/live/argument/encoding
  limits in STRUCTURED_EPOCH_0_4. No mandatory total-lifetime fuel is introduced.
- Yield returns a bounded current-state checkpoint. Cancellation is cooperative
  before the next epoch, not preemption inside an instruction. Terminal states do
  not resume. Host scheduling/watchdogs are separate integration concerns.
- Capacity exhaustion or checked integer overflow fails the WHOLE epoch without
  publishing partial state. Previously yielded checkpoints stay unchanged. The
  factorial corpus checks capacity 16 failure and 21! u64 overflow with capacity32.

This is value control in hosted/systems/freestanding profiles, not hardware access,
OS preemption, native ABI/codegen, external-effect replay or M2 pointer provenance.
None of those later contracts is inferred from the source profile. Freeze 141 is
unchanged; generics, closures and native recursive calls are not implicit additions.
