# Task admission 0.1

`ailig.task-admission/0.1` is a pure decision over an exact async task, its exact
resource budget, and an exact executor-capacity snapshot.

The result is one of:

- `accepted / capacity-available`;
- `deferred / general-queue-capacity-reserved`;
- `rejected-budget / hard-budget-unsupported`;
- `rejected-budget / budget-exceeds-capacity`.

Admission preserves recovery capacity and rejects unsupported hard limits. Version 0.1
does not consider priority or deadlines because schedule is a separate contract.
It always carries `enqueue=false`, `authorize=false`, `apply=false`, and `read_only=true`.
Acceptance therefore grants neither queue ownership nor authority to execute.

Version 0.1 remains supported for capacity-only decisions. Temporal decisions use the
separate backward-compatible `task-admission/0.2` contract.
