# Task process outcome 0.1

`ailig.task-process-outcome/0.1` is a terminal OS-process observation bound to one
trust-bound `task-running-receipt/0.2`. It carries the exact executor, process identity,
control channel, monotonic observation offset, signed exit code, and one unambiguous
termination classification:

- `completed`: exit code zero and `success=true`;
- `failed`: nonzero exit with no cancellation or deadline claim;
- `cancelled`: termination requested through the control path;
- `deadline`: termination caused by deadline enforcement.

The four boolean projections are deliberately redundant and validated so consumers
cannot interpret the same document differently. Legacy running receipt 0.1 cannot
produce this outcome.

The append-only task journal stores the outcome only after its exact trusted running
receipt. Recovery rejects orphaned or foreign outcomes and exposes the terminal
classification as status. This contract proves a terminal observation, not the
semantic correctness of program output.
