# AILIG Typed Execution Outcome 0.2

Status: normative bootstrap error algebra.

`ailig.typed-execution-outcome/0.2` gives successful and failed execution one
canonical evidence boundary. It binds the canonical body subject, complete argument
list, status, effects, and either one existing success receipt or one structured
failure.

Initial stable failure pairs are:

- `validation / invalid_body`;
- `argument / invalid_arguments`;
- `execution / arithmetic_overflow`.

`operation` is present for failures attributable to one operation and null
otherwise. Human prose, stack traces, host exception classes, paths, and timestamps
are deliberately excluded from semantic identity.

A success contains a validated `ailig.typed-execution-receipt/0.2` and no failure.
A failure contains structured evidence and no success receipt. Both cases have an
empty effect sequence in the pure core and a canonical `outcome_sha256`.

This bootstrap taxonomy is closed. Adding a code or phase is a versioned semantic
change requiring Python/Rust parity and normative vectors. Validation failure is
reported without trusting the body's declared identity: `subject_sha256` hashes the
actual supplied document.
