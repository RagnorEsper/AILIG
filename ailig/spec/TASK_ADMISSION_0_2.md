# Task admission 0.2

`ailig.task-admission/0.2` extends the pure admission decision by binding an exact
`task-schedule/0.1` and the monotonic elapsed time observed in the shared epoch.

The capacity snapshot and schedule must name the same epoch. Evaluation order is
deterministic: expired schedules are rejected, work before eligibility is deferred,
then hard-budget support, resource capacity, and reserved recovery queue capacity are
checked. A valid temporal decision is:

- `accepted / capacity-and-schedule-available`;
- `deferred / not-yet-eligible`;
- `deferred / general-queue-capacity-reserved`;
- `rejected-budget / hard-budget-unsupported`;
- `rejected-budget / budget-exceeds-capacity`;
- `rejected-schedule / schedule-expired`.

The observed offset is data, not a clock read performed by the decision function.
As in 0.1, `enqueue`, `authorize`, and `apply` remain false.
