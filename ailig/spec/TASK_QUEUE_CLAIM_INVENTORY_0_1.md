# Task queue claim inventory 0.1

`ailig.task-queue-claim-inventory/0.1` validates a complete claim hash chain and
classifies leases against one explicit monotonic observation.

Claims in the observed epoch are `active` before their lease deadline and `expired` at
or after it. Claims from another epoch are `stale-epoch`; their offsets are deliberately
not compared because monotonic values from distinct epochs are incomparable.

Sequence, predecessor hashes, unique queue entries, statuses, totals, and counts are
validated fail-closed. The inventory is canonical and read-only. It does not renew,
release, reclaim, start, or cancel any task.
