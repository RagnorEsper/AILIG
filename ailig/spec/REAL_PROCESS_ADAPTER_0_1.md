# Experimental real process adapter 0.1

The bootstrap adapter is the first effectful edge behind the pure asynchronous task
contracts. It accepts only an exact preconfigured `argv`, resolves the executable,
starts it with `shell=false` and disconnected standard streams, and requires a live
OS process observation before producing backend evidence.

The adapter does not own a private key. A caller-supplied signing boundary signs the
canonical backend attestation payload. The configured public key must then be accepted
by the executor-bound trust policy. Request, evidence, attestation, evaluation, and
receipt are persisted in causal order.

Any launch, observation, signature, trust, or persistence failure closes the process
and produces no trusted running receipt. A receipt describes only the observed running
transition; it is not an outcome or proof that the process later completed correctly.

This Python implementation is a hosted bootstrap edge. Rust remains the independent
validator for the emitted trust chain. It is not yet a production process supervisor.
Explicit wait/cancel/deadline outcomes and a Windows Job-backed adapter are
implemented bootstrap slices; resource isolation, complete crash recovery and a
general typed AILIG source/CIR process ABI remain pending. The hosted adapter emits
`task-process-outcome/0.1` through explicit wait, cancel, or deadline paths.
Deadline enforcement can be delegated to the hosted process watchdog and terminal
publication is serialized to prevent competing completion paths.
