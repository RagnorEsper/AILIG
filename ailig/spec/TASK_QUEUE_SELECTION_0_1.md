# Task queue selection 0.1

`ailig.task-queue-selection/0.1` is a deterministic, read-only choice over an exact
queue inventory and explicit monotonic observation.

Only entries in the observed epoch and inside their eligibility/deadline window are
candidates. Eligible recovery work is selected first, oldest queue observation then
entry identity breaking ties. Otherwise priority is `urgent`, `normal`, `background`,
with infrastructure ahead of cognitive work and the same stable tie-breakers.

The caller supplies a bounded count of consecutive urgent selections. At the configured
limit, an eligible background task receives one relief selection and the count resets.
This makes fairness state explicit and testable instead of hidden in process memory.

The result may canonically report no eligible task. It always has `dequeue=false`,
`authorize=false`, and `read_only=true`: selection neither removes nor executes work.
