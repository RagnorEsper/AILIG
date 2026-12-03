# AILIG pure-call ABI 0.2

Status: semantic and emission contract; linked execution pending.

## Operation

`call.pure` has one required `callee` identifier, zero or more source inputs and
exactly one `value` output. Inputs are uniquely sorted by parameter name and must
match the callee parameter names, order and types. The output type must equal the
callee result type. Calls carry no effects.

The callee must be declared in the same typed module interface. Direct recursion
and every indirect cycle are invalid in this bootstrap subset. A semantic module
is rejected before emission if its complete call graph is cyclic.

## Determinism

- Argument evaluation follows canonical input-port order.
- A call observes no ambient state.
- Integer overflow in a callee is the caller's deterministic execution failure.
- A successful call contributes one value of the declared result type.
- Implementations may not infer or silently convert argument types.

## Linking boundary

An isolated typed body can validate its callee declaration and signature, but
cannot prove an indirect cycle without the other bodies. Consequently,
`call.pure` bodies are not independently executable. The next linked-module
artifact will bind the interface and every required body by hash, prove closure
and acyclicity, and become the only accepted input to multi-function execution.
