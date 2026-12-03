# Task process reconciliation 0.1

`ailig.task-process-reconciliation/0.1` is a canonical, read-only startup snapshot for
trusted running chains that have no terminal outcome. Each entry binds the request,
running receipt, optional stable process identity, observed state, and required action:

- `running` -> `live-unmanaged`;
- `gone` -> `terminal-unobserved`;
- `reused-or-changed` -> `identity-conflict`;
- `identity-unavailable` -> `manual-reconciliation`.

All entries are currently `reattachable=false`. This is explicit: the hosted supervisor
does not retain a durable OS control handle across its own restart. It must not convert
an observed live PID into managed authority or invent an exit code for a process that
disappeared while the supervisor was offline.

`DurableProcessSupervisor` obtains a fully validated journal recovery, performs
read-only stable-identity observation, and atomically replaces a synchronized canonical
snapshot. It can load and validate that snapshot after restart. A corrupt or missing
snapshot fails closed.

Future platform handle reattachment must add a separately authorized proof and must
preserve these classifications for systems where safe reattachment is unavailable.
