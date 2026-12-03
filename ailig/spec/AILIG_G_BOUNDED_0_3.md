# AILIG-G bounded frontend 0.3

Status: executable human projection with independent Python/Rust implementations.

The source header is `ailig 0.3`, followed by module and `profile pure`. Function
types include `bool`, `u64`, `bytes<N>` and `string<N>`, where capacity is explicit
and bounded by 1048576. Parameters are unique and name-sorted.

String literals use JSON syntax and bytes use canonical `bytes"BASE64URL"`. The closed
expression set maps one-to-one to bounded CIR operations: constants, byte length,
equality and concatenation. Each `let` declares its structural type. Return is unique
and terminal.

The compiler emits a typed module interface 0.3 and hash-bound bodies 0.3 directly;
all semantic checking is delegated to the same normative artifact validators. Human
function order does not alter the canonical interface inventory. Diagnostics contain
line, column, stable code and message under `ailig.g-diagnostic/0.3`.

The formatter first compiles the program, then emits deterministic indentation,
spacing and JSON strings. It is idempotent. Python and Rust must produce identical
interfaces, bodies and formatted source.
