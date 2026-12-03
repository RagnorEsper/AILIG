# Windows task process adoption evidence 0.1

`ailig.task-process-adoption-evidence/0.1` proves that the Windows effect boundary
opened a handle after an authorized adoption request and revalidated the stable process
identity through that same handle.

The handle is opened with exactly:

- query-limited-information;
- synchronize;
- terminate.

After `OpenProcess`, creation `FILETIME` and executable path are read from the opened
handle and compared with the durable identity. A mismatch closes the handle and emits
no evidence. This closes the PID-reuse window between reconciliation and adoption.

The evidence contains a nonce-derived handle-instance hash, never the raw handle value.
It declares `adopted=true`, `effect=true`, and `read_only=false`; the adoption request
itself remains non-effectful and cannot substitute for this proof.

The adoption journal persists request before evidence with atomic, append-only,
single-use publication. Identical replay is idempotent and conflicting evidence fails
closed. The handle wrapper can terminate the adopted process and persist a bound
`cancelled` process outcome. Attestation and trust evaluation remain subsequent
contracts.
