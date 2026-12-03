# CIR 0.2 Promotion Policy

Status: active gate; current decision is **blocked**.

CIR 0.2 becomes the primary emission format only when the deterministic
`ailig.cir-promotion-evaluation/0.2` artifact returns `ready`. A human assertion,
version label, passing example, or consultant recommendation cannot bypass it.

## Required gates

All boolean gates must be true:

- canonical Python/Rust parity;
- diagnostic parity;
- dual-bundle parity;
- execution-result parity;
- trace parity;
- tamper rejection;
- complete Python suite;
- complete Rust suite.

Coverage must contain at least 100 semantically distinct programs and 1,000 seeded
generated programs. The project blocker list must be empty. Observations and blocker
names are canonical, sorted, immutable inputs. The evaluation includes the fixed
policy, computed blocker codes, decision, and canonical identity.

## Compatibility rule

Promotion changes the preferred emission and storage path, not historical meaning.
CIR 0.1 decoding, validation, deterministic execution, bundle loading, and
reproduction remain supported through the compatibility window. Removal requires a
separate policy and migration evidence.

## Current baseline

`evidence/cir_promotion_baseline_0_2.json` intentionally records the current state,
including insufficient corpus size and open Developer Preview blockers. It must
evaluate to `blocked`. Reporting `ready` before those observations genuinely change
is a test failure, not progress.
