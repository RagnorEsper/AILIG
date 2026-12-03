# Resource budget 0.1

`ailig.resource-budget/0.1` is a portable, immutable, finite resource ceiling.

It limits wall time, aggregate CPU time, memory, bytes read/written, captured output,
and process count. All limits are integers with explicit bounds. CPU time may not exceed
`wall time * max processes`, a portable upper envelope that catches inconsistent input.

`enforcement=hard` means a backend must reject an unsupported budget rather than silently
weaken it. The artifact contains no priority, criticality, CPU identity, cgroup, affinity,
host path, or operating-system controller. `authorize=false` is mandatory: a budget never
grants capability. `budget_sha256` binds the complete unsigned representation.

Backends may project this contract to cgroups v2, Windows Job Objects, a VM, or another
mechanism, but that projection requires separate evidence and cannot change the budget.
