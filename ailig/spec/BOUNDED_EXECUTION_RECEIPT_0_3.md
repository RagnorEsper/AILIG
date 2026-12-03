# AILIG bounded execution receipt 0.3

Status: executable bootstrap implementation with byte-identical Python/Rust output.

The bounded executor validates a typed body 0.3 before accepting arguments. Arguments
are checked against exact structural descriptors, then each SSA operation is evaluated
deterministically. There is no host I/O, allocation effect, locale or ambient state.

`ailig.bounded-execution-receipt/0.3` binds the body hash, typed arguments, explicit
live-capacity limit, argument and peak capacity usage, operation trace, typed result
and its own canonical hash. Validators reexecute the body under the recorded limit;
matching a hash without matching the reconstructed receipt is insufficient.

Capacity accounting charges declared maximum capacity, not occupied length. Parameters
remain live for the body and each produced SSA value adds its structural capacity.
This conservative bootstrap rule is deterministic and prevents empty values from
bypassing budgets. A later liveness version may release proven-dead SSA values.

Python and Rust must emit identical receipt objects and `receipt_sha256` for the same
body, values and limit. The public Rust command is:

```text
ailig execute-bounded-body-0.3 BODY ARGUMENTS_JSON LIMIT
```
