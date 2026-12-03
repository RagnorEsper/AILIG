# ADR 0019: Iterative control analysis and checked reference metrics

Date: 2026-11-02. Status: accepted reference-analysis hardening.

## Problem

Acyclic CFGs can still contain thousands of blocks. Recursive validation/cost walks
and composed function/block recursion can exhaust the host stack. A compact call DAG
can also describe exponentially many operations, exceeding u64 counters. Declared
array length must not amplify a tiny malformed operation into enormous allocations.

## Decision

Validate reachable CFGs with explicit worklists and bottom-up DAG order, preserving
cycle/unreachable rejection. Analyze dependency-ordered functions and blocks so
existing cost formulas only read already-computed children. Include all possible
indirect targets, but derive costs only for exported entrypoints and their transitive
call closure; unrelated function costs are not execution requirements.

Keep reference requirement metrics within u64. Use checked additions/sums and
checked semantic widths; unsupported/excessive widths return errors instead of
indexing a missing width map. Apply the range to requirement schemas/validators.
Reject mismatched array.make arity before constructing names from declared length;
zero-length arrays need no fabricated element/reference descriptor to construct.
These are reference admission/analysis policies, not target ABI or hard CPU quotas.

## Evidence

Independent tests compile, derive requirements and execute 2,048 blocks and a
32-function x32-block composition. Deep cycles/unreachable blocks fail cleanly.
A 64-level doubling call DAG and excessive array widths reject u64 metric overflow;
an unrelated expensive function does not invalidate a safe export. Malformed u64-max
array arity fails before name allocation, and zero-length edge arrays construct
correctly. Existing positive canonical requirements/receipts remain unchanged.
