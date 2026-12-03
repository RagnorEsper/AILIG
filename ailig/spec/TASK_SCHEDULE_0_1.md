# Task schedule 0.1

`ailig.task-schedule/0.1` is portable scheduling intent relative to one explicitly
identified monotonic epoch.

Eligibility and deadline are bounded millisecond offsets, never wall-clock timestamps.
The deadline must follow eligibility. Priority is one of `background`, `normal`, or
`urgent`; criticality is independently `cognitive`, `infrastructure`, or `recovery`.
These finite classes are policy inputs, not operating-system priorities.

Cancellation is either cooperative with zero grace, or termination after a bounded
grace period. The schedule contains no PID, CPU affinity, host queue, or authority.
It always has `authorize=false`, `enqueue=false`, and `read_only=true`;
`schedule_sha256` binds the complete unsigned intent.
