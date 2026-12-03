# Explicit hosted clock boundary 0.4

Status: experimental executable slice; the hosted-capability-abi gap remains open.

## Scope and layering

This is a typed, bounded observation boundary composed with an existing
structured CIR kernel. It does not reinterpret a pure operation as I/O, extend
the frozen 141-operation core, or expose filesystem, network or process APIs.
It is not the complete hosted ABI or a WASI implementation.

The artifact schema is `ailig.hosted-clock-artifact/0.4`. It embeds a validated
`ailig.structured-linked-module/0.3` whose profile must be hosted, its exported
entrypoint, existing execution limits, and 1..64 parameter bindings. At least
one binding must import a clock. A binding is either a consecutive ordinary
argument index, used exactly once, or an explicit capability/clock operation.
Clock parameters must be u64. All artifact fields and the artifact hash are
validated before any program-visible observation. Caller arguments are validated
against the declared types before sampling starts.

All observations occur at entry, in parameter-binding order, before executing
the kernel. No speculative samples, implicit retries, or duplicated observations
are permitted. The kernel can use its observations in arithmetic, branches and
calls, but this slice cannot sample inside or after those branches/calls. Two
entry observations measure the interval between observations, not kernel runtime.
Human hosted AILIG-G syntax and general interleaved effectful CIR remain pending.

## Operations and units

- `clock.monotonic-ns`: elapsed nanoseconds since the host authority instance
  began, represented as u64. It is not an absolute timestamp or cross-run clock.
- `clock.unix-ns`: unsigned nanoseconds since the Unix epoch from the OS wall
  clock. Wall time can regress. Out-of-range or unavailable readings fail with
  `clock_unavailable`; no saturation or wrapping is allowed.

Every observation carries its binding index, declared capability, operation,
public 32-lowercase-hex epoch label and value. A capture cannot mix epoch labels;
monotonic observations cannot regress within one capture. The host must choose
a fresh label per authority instance. A matching label alone does not prove
cross-receipt origin or authorize comparison of independently created sessions.

## Authority is outside the artifact

ClockAuthority is a host-owned process-local object, not deserializable program
data. It binds one exact artifact hash, a capability-to-operation allowlist, a
finite shared call count (0..64) and a lease (1..60000 milliseconds). Programs
cannot supply grants, a callback, or ambient authority in their artifacts.
Default absence of a grant denies access. Revocation and cancellation are explicit
host actions. Clones/threads share one locked counter; no concurrent overspending
is allowed. The call is consumed before observing the requested clock and is not
refunded on clock or kernel failure.

Checks linearize at each sample. Cancellation, revocation and expiration prevent
future samples; they cannot undo an existing observation. Kernel execution is
effect-free and continues under its separate logical execution limits. A clock
lease is not a hard CPU/RAM/process budget or a deadline for the entire kernel.
The trusted runtime may use its internal monotonic clock for lease bookkeeping;
those internal readings are not available to the program and do not consume its
observation count. No inference/model call occurs on this path.

These grants are intentionally process-local and observational. They do not
replace durable one-use authorization for protected filesystem/process mutations.
The latter need the existing authority, task, budget, scheduling and journal
contracts, and their own adapters and platform evidence.

## Capture, failures and replay

The outer receipt is `ailig.hosted-clock-receipt/0.4`, with read_only false.
It contains the artifact hash, original arguments, ordered observations, a
terminal host failure or nested kernel outcome, overall status and receipt hash.
An inner 0.3 pure receipt describes only computation over captured inputs; it
does not claim the entire hosted operation was pure or deterministic.

Host failures use stable codes: authority_denied, revoked, expired,
call_budget_exceeded, cancelled, clock_unavailable. They bind the next unobserved
clock binding. Captured observations remain in the receipt, the kernel is not
executed, and no host exception text enters identity. Kernel overflow/resource
failure retains all completed clock observations and the nested failure outcome.

Replay validates a complete capture or a prefix with a terminal failure, runs
only the pure computation, and reproduces the complete receipt. It never reads
a clock or consumes/grants authority. A replayed host failure is a recorded claim,
not independently established authorization history. Hashes and public epochs
prove neither clock origin nor honest live execution: a producer can fabricate
an internally consistent capture. Attestation and durable audit are separate.

## Native CLI and distributed example

```text
ailig hosted-clock check examples/hosted_clock_artifact_0_4.json
ailig hosted-clock replay examples/hosted_clock_artifact_0_4.json examples/hosted_clock_replay_0_4.json
ailig hosted-clock run examples/hosted_clock_artifact_0_4.json examples/hosted_clock_arguments_0_4.json --allow-clock timer 0123456789abcdef0123456789abcdef
```

The explicit run flag grants both read-only clock operations to that label for
this invocation, with 64 calls and a 5000 ms admission lease. Library callers can
grant individual operations. JSON cannot grant itself access. CLI output is a
receipt; consumers must inspect status, since a valid failed receipt has exit
code zero. Malformed artifacts/arguments/receipts produce a nonzero CLI error.

The fixed replay calculates (125 - 100) + 7 = 32. Live values vary. Installed
package smoke checks the example, performs live sampling, and replays the captured
receipt with identical bytes, without the development checkout or Python helpers.

## Evidence and remaining gates

Python and Rust implement independent artifact/argument/replay validation, live
clock adapters and shared-counter authority. Tests cover real readings in both
runtimes, full receipt parity, preflight before samples, missing/wrong grants,
revocation, cancellation, expiry, partial failure, call-budget races, unavailable
clock consumption, kernel failure, tampering and effect-free replay.

Remaining hosted work includes general source/CIR effect sequencing, async
completion, durable ticket/audit binding for protected effects, filesystem
handle anchoring and race tests, controlled process interfaces, scoped network
destinations/redirects/TLS, and exact-head platform conformance. This slice closes
none of those gates by implication.

Architectural reference: [Wasmtime's explicit imported interfaces and filesystem
capabilities](https://docs.wasmtime.dev/security.html). This implementation uses
its own AILIG contracts; it does not inherit Wasmtime sandbox guarantees.
