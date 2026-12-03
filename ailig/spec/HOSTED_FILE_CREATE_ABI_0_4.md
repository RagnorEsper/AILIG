# Experimental host-approved create-new wrapper 0.4

Status: partial Hosted ABI, explicit trusted operator approval. This does not promote
the general Hosted ABI or unblock Developer Preview. The frozen 141-operation
core is unchanged. There are no interleaved guest file effects or guest approval
issuance. The pure structured executor remains effect-free. A bounded persistent
provider accepts execution of one previously approved intent, as specified below.

## Artifact and preparation

`ailig.hosted-create-artifact/0.4` has exactly `schema`, `kernel`, `entrypoint`,
`target`, `limits`, `read_only: true`, and `artifact_sha256`. The identity is the
canonical SHA-256 of the object without its identity member. The kernel is a
validated pure structured linked module 0.3 with an exported entrypoint. `target`
has exactly `capability`, `path`, and `max_bytes`. Its capability follows the
existing portable name grammar. Its path is a single portable leaf accepted by
the read boundary's path grammar: no slash, backslash, traversal, drive prefix,
reserved Windows device name, trailing dot or ambient path. The return type must
be exactly `bytes<max_bytes>`, with capacity at most 1 MiB.

Arguments are exact typed runtime values for the entry signature. Preparation
validates them and executes the bounded pure kernel. A runtime failure produces
`kernel_failed` with no intent identity and no opening of the write root/state.
Malformed artifacts or arguments are rejected before any filesystem authority
is opened. There are independent Python/Rust preparation and replay paths.

## Explicit authority and approval

The native CLI is:

```text
ailig hosted-create check ARTIFACT
ailig hosted-create replay ARTIFACT RECEIPT
ailig hosted-create run ARTIFACT ARGS_FILE --approve-create CAP ROOT PRIVATE_STATE SESSION_HEX32 NONCE_HEX32
```

`--approve-create` is a trusted operator action granting this one exact operation,
not text that an artifact may supply. It must satisfy the embedding host's
one-use confirmation policy for `kernel.fs.write`. A guest/model must never have
an approval endpoint that automatically adds this flag on its own request.
`CAP` must equal the artifact target. ROOT and PRIVATE_STATE are absolute,
pre-existing, disjoint host directories, on a filesystem supporting hard links.
They are never read from artifact JSON. State must exclude untrusted writers;
the CLI does not install ACLs, enforce cross-session disk quotas, or choose a root
on the operator's behalf. Native paths do not appear in public receipts.

The live private CreateStore issuer binds its root handles and opaque approval.
Its private grant additionally binds the wrapper artifact identity, pure kernel,
entrypoint, arguments, execution limits, outcome, exact bytes, target leaf,
session and nonce. The canonical grant identity is an audit reference, not a
transferable bearer token, signature, or proof of operator consent. A host must
approve directory authority separately from approving content. Copies of receipt
JSON cannot mint approvals. Neither session nor nonce can be reissued in the
same state directory. Approvals cannot be restored across processes.

The CLI uses a 60-second approval admission lease and the underlying per-session
64-attempt/4-MiB content ceiling. Its single operation consumes one reservation.
The kernel may be recomputed while constructing/validating the record; only
effect-free computation is repeated. Actual publication is attempted at most
once per opaque approval.

## Publication and outcomes

The store persists consumption before staging, flushes the private complete file,
then publishes a hard link into the retained root with create-new semantics.
Existing targets, directories, symlinks and junctions are never overwritten.
There is no ambient reopen, append, delete, overwrite/CAS, or cross-filesystem
copy fallback. The state directory is locked against competing store issuers.
Independent authorized stores racing for one root leaf can produce at most one
successful new directory entry.

`ailig.hosted-create-receipt/0.4` has exactly `schema`, `artifact_sha256`,
`arguments`, `session`, `nonce`, `status`, `intent_sha256`, `kernel_outcome`,
`read_only: false`, and `receipt_sha256`. The receipt identity excludes itself.
Statuses are:

- `created`: publication and outcome persistence returned successfully.
- `conflict`: an existing target prevented creation and the outcome was recorded.
- `uncertain`: consumption/publication may have happened without a confirmed end.
- `kernel_failed`: pure execution failed; no store was opened and intent is null.

Successful-kernel statuses require the exact recomputed private-grant identity.
Replay checks the complete nested pure outcome and receipt consistency, without
opening any root or journal. It accepts an asserted operational status; it cannot
prove a file was created, establish current contents, authenticate consent, or
detect an attacker rewriting a status and recomputing all public hashes. That
requires a separately trusted/attested audit channel. A prior `created` outcome
does not imply the target still exists or has its original contents.

Pending attempts are never automatically republished. A crash after publication
but before a durable result stays uncertain. Equal content is not proof that
this attempt created it. Restart does not restore approval authority. Reusing a
session/nonce fails rather than silently issuing another grant. Recovery is the
underlying host-only read-only journal inspection; no recovery write is implied.

POSIX synchronizes files and directory entries using a read-open descriptor
relative to the retained Dir (an O_PATH clone cannot be fsynced). Windows flushes
files but makes no universal power-loss guarantee for directory entries. A failed
or missing CLI response must never be interpreted as proof of no publication.

## Python operator adapter

`ailig.hosted_create_0_4.intent_sha256` prepares the exact content preview without
file effects. `run_operator_approved` requires the operator-approved preview
identity plus separately trusted binary, capability and directory configuration.
It snapshots inputs, invokes an owned native process with an argv list and no
shell, and validates the returned artifact/argument/session/nonce/intent binding.
Only the Rust process performs publication. Python does not emulate writes with
resolve/check/open or trust an artifact's alleged approval.

A timeout kills/waits for that owned process and raises UnconfirmedCreateError.
Malformed, missing, foreign or unsuccessful process responses also produce an
unconfirmed result. There is no automatic retry. Publication may already have
happened; the host must inspect the journal before considering a new approval.
The adapter is a one-shot operator API, not a persistent bounded guest provider.
Input-size checks and a process watchdog do not enforce a hard OS disk/CPU quota
or make captured subprocess output a streaming memory budget.

## Evidence and remaining work

Tests include actual Python-to-native publication, independent offline replay
after deletion, changed arguments after preview, refusal without the explicit
flag/capability, concurrent competing approvals, real external junction/symlink
targets, burned session/nonce reuse, malformed/foreign receipts, and an owned
process that publishes before timing out. Store tests cover crash boundaries.

Still open: integration into the embedding application's protected operator/guest
tool registry, cross-session disk quota/compaction,
versioned trusted recovery/attestation, interleaved effects and host Results,
overwrite/CAS semantics, scoped process/network interfaces, and promotion gates.

## Bounded persistent approved-handle provider

Trusted startup, unavailable through the guest wire, is:

```text
ailig hosted-create serve-approved ARTIFACT ARGS_FILE --approve-create CAP ROOT PRIVATE_STATE SESSION NONCE APPROVED_INTENT TTL_MS REQUESTS
```

The operator explicitly approves the preview identity before startup. The child
validates the artifact, arguments and exact identity, prepares all possible
receipts, opens the store, and issues one opaque scoped approval. Ready metadata
contains only `ready: true`, artifact identity, session, nonce and intent identity.
Ready does not publish the target. No second approval is ever issued by this
process. Program/arguments/root/state remain trusted startup configuration and
cannot be changed through requests. Input files are bounded reads; aggregate
serialized artifact+arguments must be at most 1 MiB.

The conservative provider profile rejects larger budgets, without silently
rewriting an approved artifact:

| Resource | Maximum |
| --- | --- |
| call depth | 16 |
| operations | 10,000 |
| trace entries | 256 |
| argument bytes | 65,536 |
| live value bytes | 65,536 |
| trace entries multiplied by live value bytes | 1 MiB |
| static output bytes | 65,536 |
| approval admission lease | 60,000 ms |
| requests, including denied requests | 64 |
| request frame, including LF | 4,096 bytes |
| receipt JSON | 4 MiB |
| response frame, excluding LF | 4 MiB + 4 KiB |

These are admission/semantic/serialization bounds, not an OS memory/CPU/disk
quota or a promise that arbitrary OS I/O is interruptible. The trusted startup
also performs independent bounded Python replay when using the Python adapter;
its startup work is not performed on each guest request.

The private NDJSON guest request has exactly:

```json
{"schema":"ailig.create-provider-request/0.4","artifact_sha256":"HEX64","session":"HEX32","nonce":"HEX32","intent_sha256":"HEX64"}
```

All four identities must equal the startup grant. Extra fields, approval actions,
new arguments/paths/roots, malformed JSON and foreign identities are denied with
`authority_denied`, without publication. Denials consume the request budget.
Oversized or unterminated frames terminate the issuer. Exhaustion/EOF also ends
the issuer; neither endpoint silently restarts it or reapproves anything.

The response has exactly `schema: ailig.create-provider-response/0.4`, the four
frozen identity fields, `receipt` and `failure`. A denied response has null
receipt and `failure: authority_denied`. A valid request has null failure and a
complete hosted-create receipt. Public hashes still do not authenticate consent
or current filesystem state; authority resides in the private live issuer.

Only the first accepted request invokes CreateStore.apply. Its result, including
uncertain, is cached. Repeats return identical preencoded bytes and never rerun
the pure program or mutation, including after an external actor removes the
target or the lease expires. The backend retains bounded encoded result variants
and drops the preparation graph/outcomes before serving requests. There is no
automatic retry after an uncertain result or lost response.

Python OperatorCreateProvider is the trusted control plane. Its constructor is
not a guest tool. Only the zero-argument ApprovedCreateHandle.execute callback
returned by `.guest()` may be registered with an embedding guest/tool registry.
It does not accept approval data, programs, arguments, paths or resource limits.
The native wire independently enforces that restriction, even if a caller skips
the Python handle. This library does not itself register a model, start an HTTP
server, enforce identities for multiple agents, or provide a general OS sandbox.
Model-facing context needs its own token budget: the embedding application can
retain the full receipt outside the prompt and return a short status/hash summary.
Wire byte limits are not a model context budget.

The Python client owns its child, snapshots startup inputs, validates ready and
every frozen response against independently prepared receipt bytes, uses a
bounded receiver queue and serializes in-flight requests. Cancellation/revocation
does not acquire the request lock. It terminates/kills only the owned child and
never accepts an external PID. Missing, foreign, malformed or timed-out responses
make the issuer permanently unavailable and raise UnconfirmedCreateError. A file
may already have been published. No new nonce/session/approval or process is
automatically created. Closing the context releases its resources; journal data
is preserved for host inspection. Revocation cannot undo an admitted OS syscall.

Provider tests cover concurrent execution with one publication, repeats after
deletion, policy denial before journaling, frozen caller inputs, approval/root/
argument injection on the actual native wire, expiry, request exhaustion, large
frames, foreign responses, lost ACK after real publication, and cancellation
while another request holds the I/O lock. Installed bundle smoke exercises live
NDJSON, identical repeats and refusal of a forged approval field.
