# External AI Consultation Policy

Status: active project policy.

The CDBOS orchestrator may consult ChatGPT Web or another external model when a
bounded second opinion is likely to improve research, architecture, specification,
diagnostics, test design, or review quality.

## Authority boundary

An external model is a consultant, never an authority or executor.

- It receives only the minimum context needed for the question.
- Credentials, secrets, private logs, personal data, and unrelated source are excluded.
- It has no direct repository, filesystem, boot, device, or deployment authority.
- Its response is untrusted input and cannot approve or apply a change.
- Every adopted claim must be checked against primary sources when factual freshness
  matters and against local validators/tests when it affects the implementation.
- Local evidence, specifications, reproducible tests, and repository history override
  consultant prose.

## When consultation is useful

- architecture decisions with multiple credible designs;
- criticism of a proposed invariant or migration strategy;
- identification of missing edge cases and acceptance criteria;
- research synthesis or comparison with established language/runtime designs;
- review after a major specification boundary is drafted;
- diagnosis after local evidence leaves two or more plausible causes.

Routine edits, mechanical implementation, known test failures, and repository
operations should remain local because consultation adds latency and token usage
without a corresponding quality benefit.

## Required record

When a consultation materially influences the project, record:

- date and bounded question;
- context disclosed;
- useful recommendations;
- rejected recommendations and reason, when relevant;
- local evidence or tests required before adoption;
- resulting ADR, specification, issue, or commit.

The record must summarize; it must not copy credentials, private context, or an entire
external conversation.

## Cost policy

Consultation is selected for expected quality gain, not assumed token savings. The
orchestrator should prefer one focused question over repeated broad prompts and avoid
resending repository-wide context.
