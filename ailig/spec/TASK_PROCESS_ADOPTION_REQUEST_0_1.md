# Task process adoption request 0.1

`ailig.task-process-adoption-request/0.1` authorizes an attempt to recover a control
handle for exactly one `live-unmanaged` process. It composes:

- the canonical reconciliation snapshot and its exact entry;
- the trust-bound running receipt and stable process identity;
- a consumed, single-purpose `task.process.adopt` authorization in the executor
  namespace.

The request deliberately states `authorized=true`, `adopted=false`, `mutated=false`.
It is not evidence that a platform handle was opened, that identity was rechecked at
the use boundary, or that the process can be controlled.

Entries classified as gone, identity-conflict, or identity-unavailable cannot create
an adoption request. A ticket for `task.start`, cancellation, or another executor also
fails closed.

The next effectful contract must consume this request once, reopen a platform handle,
revalidate the stable identity after opening, and emit separate adoption evidence.
