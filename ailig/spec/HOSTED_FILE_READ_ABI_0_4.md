# Handle-anchored hosted file reads 0.4

Status: experimental executable slice; hosted-capability-abi remains partial.

## Composition and typed values

`ailig.hosted-file-artifact/0.4` composes an effect-free hosted structured CIR
kernel, exported entrypoint, existing execution limits and 1..64 entry bindings.
An ordinary argument binding has consecutive index and its declared runtime type.
A file-read binding declares capability, portable relative path and max_bytes;
its kernel parameter must be exactly bytes<max_bytes>. At least one import is
required. Each file is bounded to 1 MiB; aggregate declared read reservations,
including one overflow-probe byte per read, cannot exceed 4 MiB per artifact.

Artifact fields/hash, kernel, limits, all bindings and ordinary argument values
are validated before a target-file request is dispatched. All imports execute
at entry in binding order. The kernel computes over the captured bytes, including
existing branches/calls, but this slice cannot read within those branches/calls.
Source syntax, general interleaved effects and guest-catchable host Result errors
remain pending. The 141-operation shared core and pure 0.3 semantics are unchanged.

## Host authority and directory handles

FileAuthority is a host-owned object binding one validated artifact, capability
label, public epoch, call budget, byte reservation and admission lease. It is not
deserializable from program JSON. Only the host supplies an absolute native root.
Opening that trusted root is the sole ambient directory operation. The root is
retained as an open cap_std::fs::Dir; guest reads use Dir::open_with, never an
absolute joined path or resolve/check followed by ambient reopening.

cap-std and cap-fs-ext are pinned to 4.0.3 in Cargo.toml; transitive versions and
checksums are locked. Only the checked capability API is used. The bindings do
not expose open_parent_dir, open_ambient_dir, unsafe open helpers, raw handles,
or native paths. Both final and intermediate path resolution stay within the
granted directory capability. Root rename either remains anchored to the held
object or is blocked by the OS; it does not redirect authority to a replacement
directory placed at the old pathname.

Guest paths are ASCII, 1..1024 bytes, with letters/digits/underscore/dot/hyphen
and slash separators. Empty, absolute, dot/dot-dot segments, backslashes, Windows
stream/device prefixes, reserved DOS names (including COM0/LPT0), trailing dots,
spaces and control characters are rejected before dispatch. cap-std separately
handles symlink resolution and rejects escapes. The contract does not promise
that every internal symlink/junction spelling works on every filesystem.

The scope is namespace/object reachability, not data provenance. A hard link
already present beneath the root may refer to an inode also named outside it;
this does not prove that its content originated inside the root. Directory
grants include reachable mounted content. The host must choose its roots
accordingly. No writes, append, rename, delete, creation or process/network
operations are offered to the program by this interface.

## Regular files, resource accounting and cancellation

The opened handle is checked for regular-file metadata before reading data.
POSIX nonblocking open prevents waiting on an attacker-created FIFO; FIFO reads
are rejected. Windows device/stream path syntax is excluded. Directories and
oversized files fail. Each admitted read consumes one call and reserves
max_bytes + 1 before opening the target, even if the file is absent or fails.
No refund or implicit retry occurs. The extra byte detects growth beyond the
declared limit; no successful result contains more than max_bytes.

The shared counters, cancellation and revocation flags have a short mutex
critical section; filesystem I/O does not hold that mutex. Revocation/cancellation
also interrupt between chunks and before returning a completed observation.
They cannot undo already performed reads. Admission expiration prevents new
reads; it is not a hard OS I/O or whole-kernel deadline. The kernel retains its
separate logical limits. Returned bytes are an observed stream, not a guaranteed
atomic snapshot against concurrent writers.

## Python provider ownership

Python implements independent artifact/argument/replay validation and uses an
owned Rust helper for live filesystem access. It deliberately does not implement
a second, weaker ambient-path reader. The helper loads and validates the immutable
artifact once, opens the host-selected directory once, and retains that handle.
Its private stdin/stdout protocol accepts only artifact identity and binding
index; paths/limits come from the validated artifact held by the provider.
There is no socket listener, shell, executable chosen by guest data, or arbitrary
request path. Requests are limited to 8192 bytes; responses to 2 MiB.

NativeFileAuthority must be closed or used as a context manager. A per-request
timeout permanently terminates its owned provider; cancellation/revocation can
terminate it without waiting for the request lock. Startup waits at most the
larger of five seconds and the configured request wait. This supervision preserves
host control; it does not establish a hard deadline for arbitrary filesystem or
kernel behavior. The standalone native synchronous CLI requires an external
supervisor when a hard wall-clock boundary is necessary.

## Observations, failures and replay

An observation binds binding index, capability, operation file.read, relative
path, public epoch and canonical unpadded base64url bytes. A capture cannot mix
epochs. Public epochs/hashes are correlation/integrity data, not bearer grants
or attestation of honest live I/O. A replay producer can fabricate a consistent
capture; replay never authorizes a live read.

`ailig.hosted-file-receipt/0.4` has read_only false, original arguments, ordered
observations, terminal host failure or nested pure kernel outcome, status and
receipt hash. A prefix survives a later failure; the kernel does not execute
without all imported values. Kernel failure retains completed file observations.
No native path, exception message or credential appears in host failure identity.

Codes: authority_denied, revoked, cancelled, expired, call_budget_exceeded,
byte_budget_exceeded, not_found, not_regular, size_exceeded, access_denied,
io_error, backend_timeout, backend_unavailable, backend_protocol_error. Failed
reads may already have opened/read part of the file; there is no rollback claim.

Replay validates the transcript/types/bounds, executes only pure computation,
and reproduces the whole receipt without filesystem authority, file access or
provider startup. It works after the source file disappears. As with clock,
the nested pure receipt does not label the complete hosted operation as pure.

## Native CLI and evidence

```text
ailig hosted-files check examples/hosted_file_artifact_0_4.json
ailig hosted-files replay examples/hosted_file_artifact_0_4.json examples/hosted_file_replay_0_4.json
ailig hosted-files run examples/hosted_file_artifact_0_4.json examples/hosted_file_arguments_0_4.json --allow-read workspace ABSOLUTE_ROOT FRESH_EPOCH_HEX32
```

The example reads input.txt containing hello and returns length 5. run grants
64 calls, a 4 MiB reservation pool and a 5000 ms admission lease for that invocation.
Inspect receipt status: a valid failed receipt uses exit code zero; malformed
input is a nonzero CLI error. The serve subcommand is a host-internal provider,
not a program API. Installed package smoke checks real capture and offline replay.

Evidence includes cross-runtime full receipt equality, denied malformed paths,
actual external Windows junction/POSIX symlink fixtures, directory-swap races,
held-root replacement, call/byte budgets, parallel admission, revocation,
cancellation, expiry, regular-file checks, POSIX FIFO rejection, replay tampering
and provider timeout termination. The POSIX FIFO case is platform-specific; a
Windows skip is not evidence of POSIX support there. Junction negatives are
mandatory on Windows. The complete hosted gap stays open pending general effect
sequencing, durable protected writes, processes, network and final platform gates.

Primary implementation references: [cap-std Dir](https://docs.rs/cap-std/latest/cap_std/fs/struct.Dir.html),
[manual component resolution](https://docs.rs/cap-primitives/latest/src/cap_primitives/fs/manually/open.rs.html),
and [nonblocking open limitations](https://docs.rs/cap-fs-ext/latest/cap_fs_ext/trait.OpenOptionsSyncExt.html).
