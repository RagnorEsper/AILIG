# Task queue entry 0.1

`ailig.task-queue-entry/0.1` is the first durable asynchronous state transition:
`proposed -> queued`.

Construction requires an exact `async-task/0.1`, an accepted
`task-admission/0.2`, and its exact `task-schedule/0.1`. All hashes must bind, the
queue observation cannot precede admission, and it must remain before the deadline.

The append-only journal is keyed by the task's idempotency-key hash. Replaying the same
entry returns the existing value; a different entry under that key fails closed.
Publication uses a synced temporary file and an exclusive hard link, so partial files
never become queue entries.

Queued is state, not authority: `authorize=false`, `apply=false`, and `read_only=true`.
The entry cannot spawn a process or consume an authorization ticket.
