# AILIG Result Semantics 0.3

Status: normative R1 semantics; canonical values, matching, structured CIR
execution and lossless AILIG-G projection are implemented with Python/Rust
conformance.

## Purpose

`Result<Ok, Error>` represents expected, typed failure as data. It is distinct
from an interpreter failure, panic, trap or unwinding. A function returning a
`Result` returns normally in both cases.

## Canonical runtime value

A Result value is exactly one of:

```json
{"case":"ok","value":42}
{"case":"error","value":"invalid input"}
```

No ambient metadata, hidden exception, backtrace or third state is part of the
value. The `ok` payload is validated against the `ok` type node and the `error`
payload against the `error` type node. Validation is recursive and bounded to
the language maximum type depth, so nested Result values remain deterministic.

## Construction and matching

Construction selects exactly one branch and validates only that payload.
Matching is total after validation and returns the explicit pair `(case,
payload)`. Extracting a payload without first establishing its case is not part
of this semantic layer.

Python and Rust consume the same vectors in
`conformance/result_values_0_3.json`. Both must accept every positive vector,
reject every negative vector and agree on nested values.

## Explicit propagation requirement

AILIG propagation is expressed as ordinary typed control flow:

1. match the incoming Result;
2. continue with the `ok` payload; or
3. explicitly construct and return an `error` value compatible with the caller.

There is no implicit unwinding, exception stack, conversion, early return or
discard of provenance. Structured CIR provides `result.ok`, `result.error`,
`result.is-ok`, `result.ok-value` and `result.error-value`. Extraction on the
wrong executed case is a structured failure. A branch over `result.is-ok`
therefore makes the chosen payload path explicit and leaves the unchosen
extractor unexecuted. Python and Rust produce identical receipts for both paths.

AILIG-G 0.3 projects the constructor recursively as `result<Ok,Error>` and
projects all five operations without hidden control flow. The source-level gate
is `conformance/result_language_0_3.json`, evaluated by
`result_language_conformance_0_3.py`. A conforming gate run must prove exact
Python/Rust parity for compilation, formatting, source maps and transactions of
both `ok` and `error` propagation paths; absence of the independent Rust binary
is a blocking condition, not a skipped proof.

## Exclusions

Completion of this gate closes the Developer Preview P0 obligation for explicit
`Result` propagation. It does not by itself add `result` to the initial
executable `pure` freeze. Freeze promotion is a separate change to the
language-type freeze candidate and its shared conformance vectors, and remains
fail-closed until that evidence is extended explicitly.
