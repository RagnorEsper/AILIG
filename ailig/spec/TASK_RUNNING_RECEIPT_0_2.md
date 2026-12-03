# Trust-bound task running receipt 0.2

`ailig.task-running-receipt/0.2` declares `running` only from an exact start request,
claim, signed backend attestation, and matching `trusted` backend evaluation.

Attestation, evaluation, executor, public key, evidence, process, control channel,
epoch, and lease bindings are checked before construction. An `untrusted` evaluation,
an evaluation for another attestation, or altered evidence fails closed.

Version 0.1 remains readable as a legacy structurally observed receipt. New trusted
execution paths must produce 0.2.

The running journal persists each causal stage separately, in order. A 0.2 receipt is
accepted only after its exact attestation and trust evaluation are durable. Recovery
fails closed if a stage is missing, foreign, corrupt, or if the evaluation is not
`trusted`; it never reconstructs trust from a receipt alone.
