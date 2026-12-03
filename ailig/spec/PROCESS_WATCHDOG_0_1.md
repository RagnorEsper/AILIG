# Hosted process deadline watchdog 0.1

The experimental watchdog is a control-plane component independent from the cognitive
agent. Once armed with an already authorized `RunningProcess`, it waits on its own
thread and invokes the exact bound control handle when the deadline expires. It then
persists a `task-process-outcome/0.1` classified as `deadline`.

Terminal publication is serialized by the process handle. Concurrent wait, cancel, or
deadline paths can produce at most one durable outcome; later calls replay that result.

`TaskRunningJournals.incomplete()` and the Rust
`inspect-incomplete-task-processes` command return only valid, trust-bound running
chains that have no terminal outcome. They do not infer that the OS process is still
alive and do not kill by PID. Reattachment after supervisor restart requires a
platform-stable process identity stronger than a reusable PID. That identity is now
available on Windows and Linux; durable supervisor reattachment remains a later
milestone.

This hosted watchdog proves that deadline enforcement does not require another agent
decision. A production supervisor must move this responsibility into a durable service
with boot recovery and platform process handles.
