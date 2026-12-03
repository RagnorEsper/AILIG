# Task queue inventory 0.1

`ailig.task-queue-inventory/0.1` is a canonical read-only view of durable queued
entries paired with their exact schedules.

Every entry and schedule is independently validated. Schedule identity and monotonic
epoch must match the entry. Missing schedules, duplicate schedule identities, duplicate
entries, altered artifacts, inconsistent counts, and noncanonical ordering fail closed.

Pairs are sorted by queue-entry identity and the inventory records exact totals by
criticality (`cognitive`, `infrastructure`, `recovery`). Directory enumeration order is
therefore never scheduling policy. The inventory neither selects nor dequeues work.
