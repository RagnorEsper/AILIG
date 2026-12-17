# Experimental typed local AI patches 0.4

Status: experimental candidate. This is a bounded executable slice of
`ai-graph-patch`, not promotion of that gap or a general refactoring engine.

## Snapshot and projection

A snapshot is constructed only from a successfully compiled structured pure
AILIG-G module. Source is UTF-8, LF, at most 65536 bytes and has at most 2048
operation nodes. CR, VT, FF, U+001C through U+001E, NEL and Unicode line/paragraph separators are
rejected to keep line addressing identical in Python and Rust.

Each existing CIR operation has an opaque `node_id`: the canonical SHA-256 of
`{namespace:"ailig.ai-node/0.4", module, function, block, operation}`. Module,
function, block and operation names are identity keys, not content hashes.
Changing an expression preserves this identity; renaming/moving a node is not
supported by this version. A separate `revision_sha256` hashes its typed CIR
operation. Nodes include their CIR, source statement and one-based source line,
and sort by node_id. Source text is retained byte for byte; comments, whitespace
and literal spelling are preserved by projection to AILIG-G.

The snapshot binds source, full linked CIR hash, all nodes and source-name with
`snapshot_sha256`. A validator reconstructs it from source and compares the whole
artifact, rejecting unknown or modified members. `project` returns the validated
original source. `select` returns a bounded subset of validated nodes and binds
its source snapshot; it is a context view, never independent editing authority.

## Patch and authority

Patch members are exactly `schema`, `base_snapshot_sha256`, `edits` and
`patch_sha256`. Schema is `ailig.ai-patch/0.4`; edits have exactly `node_id`,
`expected_revision_sha256`, `statement`. There are 1..64 edits sorted by unique
node_id, and each statement is a single trimmed line of at most 8192 UTF-8 bytes.
The patch hash covers all other members.

Application requires an explicit list of allowed node IDs supplied separately by
the caller. A patch cannot grant itself scope. All nodes, revisions, snapshot and
patch hashes must match. Each statement must remain the same operation identity
in the same block; its output port types must remain identical. Function
interfaces, blocks, terminators and source outside the selected operation lines
cannot be changed. The whole resulting module is compiled and type/link/control
flow validated before returning a new snapshot. No files, processes or network
are touched; applying an artifact in memory is not authorization to deploy it.

The validator compares both compiled modules after removing the derived
linked and body hashes and the editable expression fields. A local edit
must preserve interface types, function and block order, entry points,
block parameters, terminators, operation order, effects, outputs, direct
callees, closed call tables and their selector inputs. Full unselected
operations must also match. Changing a call target requires a graph edit
outside this protocol. A structural rejection produces no edit receipt.

The returned receipt binds the old/new snapshot hashes, patch and changed node
IDs. Stale patches fail; two callers using the same old snapshot cannot silently
apply sequentially to a newer snapshot. Durable multi-writer CAS/storage is an
integration requirement, not provided by this in-memory operation.

## Repair and evidence

A model-independent repair helper tries at most 8 caller-provided candidate
patches, preserving explicit scope, and records bounded diagnostics and hashes.
It abstains if all fail. Compilation demonstrates structural validity, not
program correctness: semantic test execution remains a separate mandatory check
for a project that needs behavioral guarantees. No model is silently invoked.

The Python/Rust corpus must cover source projection, valid behavior changes,
stable identities, typed-CIR equivalence, stale bases/revisions, unknown IDs,
duplicate edits, scope escape, multiline injection, unknown references, changed
types and malformed hashes. A benchmark reports serialized context and patch
bytes against complete source on the same corpus. Bytes are not tokenizer tokens
or evidence that a model repairs programs correctly.

## Optional behavioral selection in Python

`repair_with_examples(snapshot, candidates, allowed_node_ids, examples)`
runs the existing structural and scope checks before executing pure structured
code. Each caller-provided case contains `entrypoint`, typed `arguments` and a
typed `expected` result. The function accepts one to sixteen cases totalling
at most 64 KiB and up to eight candidates. It uses a fresh fixed budget per
case of 16 call frames, 1024 operations, 2048 trace entries, 65536 argument
bytes and 262144 live bytes.

An execution failure or a different canonical typed result disqualifies the
candidate. The first candidate passing all examples yields `examples-passed`.
Otherwise the function abstains. The report includes case-set and outcome
hashes, budgets and attempted candidates. No external test code is accepted.
This experimental Python API leaves structural `repair` and the portable
graph protocol unchanged. Passing examples does not establish equivalence.
