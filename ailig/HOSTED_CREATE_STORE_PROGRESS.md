# Host-only create-new store: experimental foundation

`validator-rs/src/hosted_create_store_0_4.rs` is a publication primitive for a
protected file-write ABI. The primitive itself is host-only; the later bounded
`serve-approved` adapter exposes guest execution of one frozen, operator-approved
intent, never approval issuance. See `spec/HOSTED_FILE_CREATE_ABI_0_4.md`.
Neither slice completes the Hosted ABI. The 141-operation core is unchanged.
The original slice was documented when four gaps remained; this is historical.
As of the 2026-12-01 M2 candidate in `codex/ailig-completion`, the normative
matrix records three open gaps: `hosted-capability-abi`, `systems-effects`
and `ai-graph-patch`. Developer Preview promotion remains blocked.

The trusted host opens two pre-existing, disjoint directories. The state directory
must be inaccessible to untrusted writers; this module does not install ACLs.
Both directories must support hard links on the same filesystem. There is no
copy fallback. Held directory handles anchor publication and journal operations.

`approve_once` is an explicit host/operator action. Its opaque approval binds the
live issuer, session, nonce, portable leaf name, exact bytes (at most 1 MiB), and
monotonic admission expiry (at most 300 seconds). A private grant is flushed before
returning. Approvals cannot be deserialized or restored after restart. Session
identifiers and approval nonces cannot be reused in a state directory. Never
expose issuance as automatic guest authorization.

`approve_program` first validates and executes the exact pure structured linked
program with typed arguments and execution limits. Only successful bytes<N>
results bounded by 1 MiB can be approved. The private grant binds hashes of the
kernel, arguments, limits and execution outcome alongside the exact target and
bytes. Changing caller arguments afterwards cannot alter the opaque approval.
The returned grant identity is an audit reference, not a bearer token. Raw-byte
`approve_once` remains a trusted host primitive, never a guest authorization API.

Per-session admission defaults to 64 approval attempts and 4 MiB of content,
with configurable lower budgets. Reservations are not refunded on journal errors
or target conflicts. `revoke`/`cancel` stop new admission and are checked again
after staging. They cannot interrupt an OS syscall or undo a publication already
admitted. Completed repeats remain available after revocation. These content
budgets do not constitute a filesystem quota across successive sessions.

`apply` serializes operations, persists consumption first, flushes a private stage,
then publishes with a create-new hard link. Existing targets are never replaced.
Repeated completed attempts return their historical outcome even if another actor
subsequently edits/removes the target. This does not assert current file content.
An OS lock excludes independent stores sharing the state directory.

`inspect` is read-only recovery. Without a complete recorded result, an attempt
is uncertain and never automatically republished, even if matching content exists.
Private stage files are retained. Quota, compaction and garbage collection are
not implemented; the host must bound admission and disk use before guest exposure.

POSIX directory entries are synchronized in addition to file flushes. Windows
uses file flushes and create-new publication without claiming full power-loss
durability of directory entries. Hardware/filesystem limitations still apply.
An apply error is never proof that no state changed; inspect pending attempts.

Tests cover creation, repeat after external mutation, conflict consumption, unsafe
paths, session reuse, competing stores, foreign issuer, expiry, corrupt outcomes,
concurrent repeats, existing directories, and actual child-process termination
after consumption, staging, publication and completion. Crash hooks compile only
in tests and do not exist in shipped binaries.

The experimental host wrapper now supplies schemas, independent Python/Rust
receipt validation/replay, `ailig hosted-create`, and the explicit Python
`run_operator_approved` adapter. It binds the wrapper artifact identity into the
private grant. See spec/HOSTED_FILE_CREATE_ABI_0_4.md. This is an operator API;
it must not become an automatic guest approval tool.

The bounded persistent serve-approved provider now accepts only execution of
one frozen operator-approved intent. Its NDJSON wire cannot issue approval or
change configuration; Python exposes a zero-argument ApprovedCreateHandle.
Request/response schemas and installed smoke cover the separate control/guest
planes, cancellation, denied inputs, repeated requests and lost responses.

Before application integration: protected tool-registry/operator UI wiring,
storage quotas across sessions, trusted recovery/attestation,
and final-revision platform evidence are still required. Developer Preview stays
blocked; all four semantic gaps remain open.
