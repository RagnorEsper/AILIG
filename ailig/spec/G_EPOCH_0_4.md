# AILIG-G resumable loop projection 0.4

Status: experimental effect-free four-profile source projection, no shared-freeze promotion.

After the explicit profile header, before aliases/functions, write:
Use `ailig 0.4` with any of the four value profiles, or legacy 0.3 with pure only.

```
epoch predicate step state state fuel 2
```

The first two names identify exported predicate and step functions. `state NAME`
selects an existing step parameter by name, not an unchecked numeric port. `fuel`
is a canonical decimal 1..64. Aliases and ordinary structured function bodies keep
the structured value grammar (including indexed graph bindings). Both functions must have identical ordered parameter
contracts; predicate returns bool, step returns the selected state's type. All
other arguments remain invariant. Duplicate or misplaced directives fail closed.
A step may use linked direct/closed-table calls under their existing contracts.

`g_epoch_0_4.compile(source, typed_arguments, limits)` and native CLI
`compile-g-epoch-0.4 SOURCE ARGUMENTS LIMITS` independently produce the existing
conditional-loop CIR plan. Arguments and limits are host-provided runtime inputs,
not executable source or ambient authority. Epoch validation applies its existing
wire, value, trace/live product and work bounds. Feed the plan to
`start-loop-epochs-0.4` and `execute-loop-epoch-0.4` / `cancel-loop-epoch-0.4`.
There is no mandatory total-lifetime iteration count. Each call returns a finite,
bounded yielded/completed/cancelled outcome; the caller schedules further epochs.

`format-g-epoch-0.4 SOURCE` preserves a canonical directive and aliases; compiling
the formatted source produces identical CIR for identical inputs. Formatting and
mapping validate function/state/signature references even without runtime inputs.
`source-map-g-epoch-0.4 SOURCE NAME` returns the public epoch map: an outer hash
binds the actual UTF-8 source and directive line, and `body_map` explicitly hashes
the source projection with the directive replaced by a blank line. Function and
operation positions remain those of the original source. The Python map validator
rebuilds the entire map, rejecting stale hashes, edits and extra members. A map
is provenance data, not execution permission or attestation.

Limits: one top-level value state transition loop per program, no native cyclic
CFG loops, unbounded stack, native recursion, hosted effects or systems backend.
Nested/repeated control and explicit recursive-style frames can be represented in
state as specified and tested in SOURCE_STATE_MACHINES_0_4. Every declaration must
be effect-free AILIG ABI before execution; a profile header grants no authority. Native CLI bounds source reads to 1 MiB
before UTF-8 decoding. The original 0.3 bounded parser still rejects the directive.

Source formatting uses the budget-preserving compact fallback of ADR0020 when
normal indentation or alias expansion would exceed the admitted 1 MiB source
budget. It retains the declared profile and epoch directive.
