# ADR0020: budget-preserving source formatting

Status: accepted for the experimental M1 source projections.

A valid source can use many aliases whose resolved body spellings fit the
compiler's expanded-source budget. Retaining those declarations while printing
resolved body types can nevertheless exceed the 1 MiB source admission limit.
Indentation alone can also move an exactly-at-limit source beyond that limit.
Such output breaks compile/format/compile closure.

Python and Rust therefore use their normal canonical formatter when its output
fits the source budget. Otherwise they emit a compact projection of the already
validated input: trim line indentation, remove blank and whole-comment lines,
retain original body type and literal spellings, and sort alias declarations.
The three header lines and optional epoch directive precede aliases. Functions
remain in their original order. A final newline is omitted only if needed to
remain within the limit. This projection cannot be larger than its admitted
input except for that optional newline. It is deterministic and idempotent for
each input and preserves canonical CIR; it does not promise one unique source
spelling for every semantically equivalent program.

This changes formatting, not grammar, type identity, runtime authority, or the
source admission budget. Source maps still bind the original input. Regression
tests compare independent Python/Rust formatting and verify semantic roundtrips
for a large alias expansion and an exact-1-MiB literal without a final newline.

Witness: `ailig/tests/test_source_projection_budget_0_4.py`.
