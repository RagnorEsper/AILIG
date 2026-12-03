# Backend start evidence and running receipt 0.1

`ailig.task-backend-start-evidence/0.1` binds an authorized start request and active
claim to an external backend observation, opaque backend/process/control-channel
identities, the same monotonic epoch, and a start observation inside the claim lease.

`ailig.task-running-receipt/0.1` composes that exact evidence with the request and claim.
Only this receipt declares `state=running` and `start=true`. It remains read-only and
does not itself perform another effect.

The observation hash must originate at the backend boundary; the cognitive planner
cannot substitute inference or requested state for an observation. Cryptographic
backend attestation remains a later trust-layer contract.

Requests, backend evidence, and running receipts are persisted in separate append-only
journals. Evidence requires its exact durable request; a receipt requires both durable
predecessors. Replay is stable and recovery distinguishes `requested`, `observed`, and
`running`.
