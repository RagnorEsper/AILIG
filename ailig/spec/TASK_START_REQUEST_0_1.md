# Task start request 0.1

`ailig.task-start-request/0.1` is an authorized but non-executing dispatch request.

It requires exactly one active claim in an exact claim inventory and a durable
single-use ticket-consumption receipt scoped to capability `task.start` and namespace
equal to the claimed executor. Expired or stale claims and mismatched scopes fail closed.

The artifact records `authorized=true`, but also mandates `start=false`, `apply=false`,
and `read_only=true`. Authority to ask is not evidence that the backend started a
process. Only a later backend receipt may establish `running`.
