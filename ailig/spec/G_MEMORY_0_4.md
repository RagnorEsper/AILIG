# AILIG-G explicit memory source 0.4

This versioned, lossless textual projection compiles directly to typed memory
CIR using the declared profile. It does not compile pointer types as pure and
then retag a module. It complements existing value-source shorthand; the initial
memory syntax deliberately keeps typed ports and contracts explicit for audit.

Each statement occupies one line. Blank lines and full-line `#` comments are
ignored. Whitespace may surround a statement. JSON payloads must be canonical
(sorted keys, no insignificant whitespace, UTF-8, exact integer domain).
Duplicate JSON members, floats, unknown members and authority-bearing handle
literals fail. Maximum source size is 1 MiB. Symbols follow CIR identifier rules.

```
ailig memory 0.4
module example
profile hosted
type u = {"kind":"primitive","name":"u64"}
fn main = {"effects":[],"entry":"entry","export":true,"parameters":[],"result":"u"}
block entry = []
let answer:u = const.value {"effects":[],"inputs":[{"literal":7,"name":"literal","type":"u"}]}
return {"value":{"source":"answer:value","type":"u"}}
endblock
end
```

Types are canonical structural descriptor nodes, including reference/pointer,
slice, aggregate and graph types. Aliases are declared before use. A function
declaration supplies parameter type aliases, result, effects, exported flag and
explicit entry block. Blocks must be canonically ordered, with typed named
parameters. Every `let NAME:TYPE = OPCODE JSON` supplies inputs/effects plus the
operation's closed metadata; output identity follows the left-hand side.
Ports use `type` aliases, never source-supplied type hashes. Parameters are
`{"name":"x","type":"u"}`; operands additionally have literal or source.
Function definitions end with `end`, blocks with `endblock`.

`return`, `jump` and `branch` statements carry the corresponding CIR terminator
payload excluding kind. Edge operands carry type/source, not operand names.
For example jump has target/arguments; branch has condition, true_target,
false_target, true_arguments and false_arguments. `static NAME = JSON` has
region/type/value and is outside functions. Explicit source entry names preserve
modules whose lexicographically first block is not their entry block.

Python `g_memory_0_4.compile`, `format`, `format_module`, `source_map` and
`validate_source_map` independently match the native compiler/formatter/map.
Native commands: `compile-g-memory-0.4 SOURCE`, `format-g-memory-0.4 SOURCE`,
`source-map-g-memory-0.4 SOURCE NAME`.

Formatting assigns deterministic type aliases, preserves CIR identity and is
idempotent. Maps bind exact source bytes, module identity and original function,
block and operation line positions; changing and rehashing a map is insufficient
without recompilation. Compilation is not execution or capability admission:
bind the compiled module to a model, capabilities, arguments and execution limits
with `memory_execution_0_4.build_program`, then execute the bounded program.

## Physical lines

Use LF or CRLF. Both compilers reject bare CR, VT, FF, U+001C through
U+001E, NEL, U+2028 and U+2029 as raw separators, including in comments.
Source maps bind the original bytes. JSON booleans and integers remain distinct.
