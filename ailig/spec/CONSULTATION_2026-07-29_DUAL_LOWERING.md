# Consultation: dual lowering for CIR 0.1 and CIR 0.2

Date: 2026-07-29

Consultant: authenticated, persistent ChatGPT Web conversation dedicated to
AILIG/CDBOS. The consultant has no repository access or mutation authority.

Context disclosed: public architectural summary of the AILIG type descriptors, typed
module interface, pure SSA body, deterministic Python/Rust interpreters, and the
planned migration from textual CIR 0.1 to hash-typed CIR 0.2. No repository files,
credentials, logs, personal data, or unpublished implementation details were sent.

## Question

Critique a dual lowering that preserves CIR 0.1 while generating CIR 0.2; identify
semantic drift risks, a realistic implementation order, and objective acceptance
criteria.

## Useful recommendations

- Do not implement independent `lower_to_cir01` and `lower_to_cir02` semantic paths.
- Introduce one normalized semantic IR, then make both CIR emitters passive
  serializations of it.
- Define cross-version equivalence in observable behavior, signatures, SSA flow,
  dependencies, diagnostics, and receipts rather than textual similarity.
- Freeze canonicalization rules before broad adoption because small changes cascade
  through content identities.
- Keep diagnostics in analysis before format-specific emission.
- Compare both executions systematically, including overflow and boundary values.
- Promote CIR 0.2 to primary only after the dual path is deterministic and equivalent.

## Project decision

Adopt the recommendation to build one semantic IR before dual emission. The next
milestone is therefore not a direct second lowering. It is a typed, format-neutral
semantic module derived once from the existing parsed AST.

Acceptance requires:

1. one analysis result feeds both emitters;
2. repeated compilation produces identical 0.2 artifacts and hashes;
3. all currently supported pure constructs map to both formats;
4. CIR 0.1 behavior and diagnostics do not regress;
5. CIR 0.1 and CIR 0.2 executions agree for the shared executable subset;
6. Python/Rust continue to agree on every canonical 0.2 artifact and receipt.

No recommendation is accepted merely because the consultant proposed it; these gates
must be implemented and pass locally.

## Follow-up before implementation

The persistent consultant reviewed the concrete Rust situation: the compiler already
had typed `PureModule`, `ValueType`, `Literal`, `Port`, `Opcode`, `Operation`,
explicit operation order, and a separate source map.

Its useful additional recommendations were:

- promote that representation instead of creating a parallel IR;
- first extract the format-neutral types without a large behavioral rename;
- move `from_json` and `to_json` behind CIR 0.1 decode/encode adapters;
- keep semantic validation outside emitters, while allowing each emitter to reject
  unsupported future features explicitly;
- prove decoupling by constructing and validating a semantic module without JSON;
- feed one module to both codecs and compare execution, not textual layout;
- keep source maps optional and non-semantic.

These recommendations were accepted only after the local compatibility,
determinism, and execution-equivalence tests passed.
