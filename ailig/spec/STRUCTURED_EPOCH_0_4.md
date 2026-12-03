# Experimental resumable value loop epochs 0.4

Status: experimental value control, coordinated by ADRs 0017/0018; no native ABI/effects.

The existing conditional-loop plan 0.4 is the immutable program, including its
initial typed arguments, predicate, state-preserving step and per-invocation limits.
All four value profiles are admitted. Every declared function must have empty
effects and AILIG ABI, even when unused. No external-effect provider or memory
override is supplied. The existing plan/checkpoint format remains unchanged.

`start` validates the program and emits a loop-checkpoint/0.4 containing its hash,
typed arguments, null parent, terminal=false, read_only=true and canonical hash.
`execute_epoch` requires both the checkpoint and its independently retained expected
hash. It validates the exact members, program identity, argument types/values and
hash before computation. Initial checkpoints must contain the initial arguments.
Python snapshots inputs; Rust borrows immutable values.

Each epoch executes at most the plan fuel, then emits loop-epoch-outcome/0.4:

- yielded: predicate still true at the bound; state can resume in another epoch;
- completed: predicate false; terminal checkpoint;
- cancelled: caller requests cancellation before computation; unchanged state,
  zero steps, terminal checkpoint and no loop execution hash.

Every new checkpoint links the input checkpoint hash and holds only current state.
It carries neither an ever-growing execution trace nor a total-iterations counter.
There is no total-lifetime fuel: for example, an infinite bool-toggle program can
continue through arbitrarily many host-scheduled epochs with bounded checkpoints.
Programs with checked-counter overflow still fail according to their own semantics.
Terminal checkpoints reject further execution. Predicate/step/resource failure
returns an error without publishing a partial checkpoint; the input is unchanged.

## Conservative admission policy

- Epoch fuel 1..64; call depth <=16; operations and trace entries <=10,000 each.
- Argument and live-value budgets <=65,536 bytes; trace*live <=1 MiB.
- (2*fuel+1)*per-call operation budget <=1,000,000.
- Encoded program <=1 MiB; encoded checkpoint arguments <=64 KiB, validated also
  before emitting the next checkpoint. Checkpoint history does not accumulate.

These semantic/encoding bounds are not hard OS CPU/RAM quotas or a universal
wall-clock timeout. Cancellation is cooperative before an epoch, not asynchronous
preemption during an instruction. A host must schedule calls and can use a process
watchdog for wall-clock isolation. This implementation starts no background loop.

## Trust and scope

Checkpoint hashes establish consistency relative to a trusted retained anchor;
they do not authenticate origin or prove an alleged past execution. Supplying an
anchor recovered from the same untrusted text defeats that trust assumption.
This effect-free mechanism grants no filesystem/process/device authority. Concurrent
writers, durable publication/CAS, crash recovery and checkpoint-store identity are
host integration obligations; no exactly-once effect execution is claimed.

The CLI exposes start-loop-epochs-0.4 PROGRAM and execute-loop-epoch-0.4 PROGRAM
CHECKPOINT EXPECTED_HASH (or cancel-loop-epoch-0.4). These are experimental artifact
tools. G_EPOCH_0_4 supplies source declarations; SOURCE_STATE_MACHINES_0_4 defines
explicit nested-loop/activation-stack alternatives. Indexed recursive graphs and
closed typed dispatch compose in all four value profiles. Native stack/ABI/effects
remain outside this mechanism.
The CLI reads at most 1 MiB of program input and 128 KiB of checkpoint input before
JSON parsing. These wire/file limits include whitespace and are separate from the
canonical encoded-state limits; oversized input is rejected before deserialization.
