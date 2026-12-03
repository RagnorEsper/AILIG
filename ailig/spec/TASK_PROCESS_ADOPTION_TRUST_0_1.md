# Task process adoption attestation and trust 0.1

The adoption effect is cryptographically separated from its authorization:

- `task-process-adoption-attestation/0.1` signs the complete adoption evidence with
  Ed25519;
- `task-process-adoption-trust-evaluation/0.1` binds that attestation to the exact
  adoption request, stable identity, executor, trust policy, and public key.

A valid signature is necessary but insufficient. The evaluation is `trusted` only when
the request executor equals the policy executor and the signing key is allowlisted.
Unknown valid keys and executor mismatches remain explicit `untrusted` results.

Python and Rust independently verify signatures and produce byte-identical trust
evaluations. The next step is append-only persistence of attestation/evaluation and a
trust-bound adopted-control receipt before privileged use of the reopened handle.

`task-adopted-control-receipt/0.1` now composes the exact request, adoption evidence,
attestation, trusted evaluation, executor, stable identity, and handle-instance hash.
It declares control availability without performing another effect. Untrusted or
foreign chains cannot create the receipt.

The append-only adoption journal persists every stage under the request identity and
recovers only an unbroken chain. A trusted receipt advances recovery to `controlled`.
Windows termination through an adopted handle requires that exact receipt and rejects
a receipt bound to another request, evidence, identity, or handle instance.

Termination additionally requires a durably consumed `task.process.terminate` ticket.
Its principal and namespace must match the adoption request and executor. A fabricated,
wrong-capability, or non-durable consumption is rejected before `TerminateProcess`.

`task-adopted-termination-receipt/0.1` closes the chain after the effect. It binds the
adopted-control receipt, durable termination consumption and process outcome, with
byte-identical Python/Rust construction. The adoption journal persists it as the only
terminal successor of `controlled`.

Before the operating-system effect, `task-adopted-termination-intent/0.1` is persisted.
It binds the same control and consumed authorization plus the requested exit code.
Recovery exposes an intent without a final receipt as `termination-pending`, never as
successful or still normally controlled.

`task-adopted-termination-reconciliation/0.1` observes the durable original identity.
It maps `running`, `gone`, and `reused-or-changed` to explicit non-mutating actions and
always sets `retry_automatic=false`. The journal persists the result and exposes states
such as `termination-pending:gone`.

Administrative resolution requires a durably consumed
`task.process.resolve-termination` authorization. The mapping is fixed: a running
identity stays pending, a gone identity closes as terminal-unobserved, and an identity
conflict is quarantined. Resolution is read-only and never fabricates an outcome.

`task-process-adoption-inventory/0.1` provides the operational projection. Entries are
sorted by request identity, point to the latest durable artifact, and expose verified
counts for open, pending, resolved, and terminal chains. Python and Rust produce the
same canonical inventory.

Snapshots publish `current.json` by atomic replacement and retain content-addressed
diffs. `task-process-adoption-inventory-diff/0.1` reports sorted added, changed, and
removed chains, including empty initial observations, with Python/Rust byte parity.

`task-process-adoption-watchdog-evaluation/0.1` classifies each transition as info,
warning, or critical and routes it to the orchestrator or operator. Every alert is
`notify-only`; the evaluation is incapable of triggering process effects.

Watchdog evaluations are append-only. A single-use acknowledgement requires
`task.process.ack-watchdog` in `watchdog.process-adoption` and binds the evaluation's
unchanged severity and alert count. Acknowledgement records review; it does not erase
or downgrade alerts.

`task-process-adoption-watchdog-backlog/0.1` projects the journal into sorted pending
and acknowledged entries. It counts pending info, warning, and critical evaluations
separately and points each entry to its current durable head.
