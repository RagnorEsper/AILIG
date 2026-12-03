# ADR 0014: Explicit reference call-stack admission

Date: 2026-11-02. Status: accepted reference-runtime resource policy.

## Problem

Acyclic does not imply shallow. Recursive DFS in module validation and recursively
implemented requirement/runtime calls could exhaust the host stack on a deep DAG
before a guest runtime budget could produce a controlled failure.

## Decision

Validate the entire possible call graph bottom-up using dependency counts and an
ordered work queue. Include all direct and table edges. Reject cycles without host
recursion. Compute the maximum depth for every function (including unexported ones)
and reject a structured linked module with a path exceeding 64 frames. The root
counts as one. Retain stricter caller-supplied depth limits at execution time.

This tightens bootstrap admission: previously accepted deep acyclic modules above
64 are now explicitly unsupported, not silently reinterpreted. Bodies/types/receipts
inside the limit keep their canonical identities; the 141-operation freeze is not
expanded. Both independent reference implementations apply the same admission.

## Evidence and limits

Differential tests compile, derive requirements and execute direct and table chains
at 64 frames, reject 65, and exercise a 10,001-node graph in the Python admission
helper without recursion. Existing indirect cycles still fail closed.

This is a reference call-stack bound, not an AILIG native ABI, portable stack-size
proof, recursion implementation, or general bound on every validator/allocation.
Explicit epoch state transitions remain available for long-lived computation.
General recursion or an expressive explicit-stack source alternative and recursive
data contracts still require their own M1 implementation/evidence.
