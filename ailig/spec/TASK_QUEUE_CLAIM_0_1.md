# Task queue claim 0.1

`ailig.task-queue-claim/0.1` is the durable, non-executing transition
`queued -> claimed`.

Construction binds the exact selected queue entry, selection, executor-capacity
snapshot, and monotonic epoch. Claim time cannot precede queue/selection observations.
A finite lease deadline is recorded, but no process is started.

Claims form a sequence-numbered hash chain. Each record persists the selection's
fairness counter before and after the choice. The append-only journal requires the exact
predecessor, permits identical replay, rejects a second claim for the same entry, and
publishes each sequence atomically. Concurrent writers for one sequence cannot both win.

`start=false`, `authorize=false`, `apply=false`, and `read_only=true` are mandatory.
Claiming reserves scheduling ownership; it does not grant operational authority.
