# AILIG total bounded execution outcome 0.3

Status: executable bootstrap implementation with Python/Rust parity.

`ailig.bounded-execution-outcome/0.3` makes execution total. It always returns a
hash-bound `succeeded` or `failed` artifact for JSON inputs; expected validation,
argument and resource failures do not escape as host exceptions.

Every outcome binds both the body's declared identity (or null) and the canonical
hash of the body document actually supplied. It also embeds the raw arguments and
limit. Success contains a bounded execution receipt. Failure contains a closed triple
of `phase`, `code` and stable `detail`.

Initial failure algebra:

- `validation/invalid_body`;
- `arguments/invalid_container`, `wrong_arity`, `invalid_value`;
- `resources/invalid_limit`, `capacity_exceeded`;
- `execution/internal_error`, reserved for an unexpected failure after validation.

Outcome validation reruns the total operation and requires complete object equality.
Python and Rust must agree for success and every public failure category.
