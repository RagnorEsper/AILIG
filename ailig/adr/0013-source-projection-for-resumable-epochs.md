# ADR 0013: Source projection for resumable epochs

Date: 2026-11-02. Status: accepted experimental pure source extension.

## Context

Resumable loops already execute independently in Python/Rust but required manual
plan assembly. M1 requires source and canonical representation to agree without
changing existing bounded semantics or implying a native stack implementation.

## Decision

Expose one typed top-level predicate/step loop using an explicit epoch declaration.
Resolve the state by parameter name; retain the existing plan/checkpoint semantics,
per-epoch budgets and independent host scheduling. Validate static function contracts
in compiler, formatter and source map. Preserve original line positions by blanking
only the directive in the ordinary structured projection, explicitly recorded and
hashed within the outer epoch map. Add independent Rust parser/CLI and differential
positive/negative tests, including CRLF, aliases and cancellation via existing runtime.

## Consequences

AILIG can express pure long-lived state machines in source. This is not arbitrary
recursive execution or general/nested loops and does not promote systems effects.
Recursive type identity and broader profile projections remain separate work.

Profile-admission update: ADR 0017 extends computational epochs/tables to all four
value profiles with explicit effect/ABI and unsupported-memory gates. The original
pure-only restriction above records the earlier implementation stage.
