# Executor capacity 0.1

`ailig.executor-capacity/0.1` is an immutable observation of one executor's finite
resource and queue capacity at a named epoch.

It uses the same portable dimensions and bounds as `resource-budget/0.1`, adds bounded
queue capacity/depth, reserves queue slots for recovery, and states whether hard budgets
are supported. The CPU envelope and queue arithmetic are validated fail-closed.

The snapshot is `read_only=true`; it does not reserve resources, enqueue work, authorize
an operation, or describe host-specific controllers. `capacity_sha256` binds the entire
unsigned observation. A later state transition must prove which snapshot it used.
