# Stateful temporal memory program 0.4

The stateful program executes the existing temporal operations from an explicit,
complete state rather than assuming all regions are absent and loans inactive.
Initial regions and loans must cover the memory model in canonical order. Active
loans require live regions and safe aliasing rules are checked before execution.

The same lifecycle, initialization, raw-access and loan rules used by structured join
proofs apply to every operation. The executor does not force closure; its receipt
binds initial state, exact trace and final state. This makes persistent iteration
possible while retaining fail-closed temporal authority. Python and Rust produce the
same receipt and errors.
