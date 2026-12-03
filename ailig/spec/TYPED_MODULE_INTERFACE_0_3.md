# AILIG typed module interface 0.3

Status: normative bootstrap implementation with Python/Rust parity.

`ailig.typed-module-interface/0.3` is the public type environment for CIR 0.3.
It retains the module/profile/function closure rules from 0.2 but exclusively embeds
`ailig.language-type-descriptor/0.3` values. Mixing descriptor versions is invalid.

Types are unique and ordered by `type_sha256`. Every descriptor whose root is a
function must be referenced by exactly the closed function inventory, function names
are unique and sorted, and at least one function is exported. The module hash covers
the complete environment.

Version 0.2 remains unchanged and does not accept 0.3 descriptors or interfaces.
This interface defines no executable operation by itself; typed bodies and execution
receipts are separately versioned gates.
