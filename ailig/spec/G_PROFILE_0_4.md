# Four-profile value source projection 0.4

Status: experimental frontend; no promotion of profile effects or native backend.

Use `ailig 0.4`, `module NAME`, and exactly one of `profile pure`, `profile hosted`,
`profile systems`, `profile freestanding`. Function, alias and operation syntax is
the existing structured value syntax. Source is limited to 1 MiB UTF-8. The 0.3
frontend keeps its existing pure-only admission; selecting the 0.4 CLI is explicit.

Python `g_profile_0_4.compile(source)` and native `compile-g-profile-0.4 SOURCE`
produce interface, bodies and linked CIR. The frontend parses the value language
through the independently implemented structured parser, rebuilds type descriptors
for the declared profile, retargets ALL typed ports/function declarations, rebuilds
canonical module/body/link identities, and validates the final target-profile CIR.
Literal data is opaque: strings or records containing metadata-like text/keys are
never rewritten. This is profile-specific semantic embedding, not textual source
replacement of identifiers or values. No source-level capability is fabricated.

Native `run-g-profile-0.4 SOURCE ENTRYPOINT ARGUMENTS LIMITS` compiles and uses the
existing structured linked outcome runtime. Runtime arguments are explicitly typed
with the target-profile identities. Supplying pure identities for systems inputs
fails; a profile marker is part of type/module identity, not ambient authority.

`format-g-profile-0.4 SOURCE` emits canonical source with the declared profile.
`source-map-g-profile-0.4 SOURCE NAME` maps ORIGINAL UTF-8 source/positions to the
final target-profile module/link hashes and declares its profile. The public schema
is closed. Python validation rebuilds the map and rejects stale/edited/extra data.
Source maps are diagnostic provenance, not signatures or authorization.

The corpus executes every experimental integer opcode in every profile (430 x 4),
compares full independent runtime outcomes, and covers aliases/direct linked calls,
formatter idempotence, original CRLF/comment positions, profile-distinct identities,
opaque literals, invalid profiles, size policy and unsupported-profile rejection.

Scope: effect-free structured values supported by the underlying frontend. Does
not expose references/raw pointers/slices, hosted I/O, unsafe, MMIO, interrupts or
native ABI/codegen. `call.table` accepts effect-free AILIG targets across profiles
under ADR 0017. Epoch declarations use the coordinated G_EPOCH projection with the
same 0.4 header/value grammar; its CLI compiles the runtime-bound epoch plan rather
than an ordinary linked entrypoint. This is an incremental versioned projection,
not a claim that every registry declaration is now source executable. Freeze 141
and existing 0.3 semantics remain unchanged, subject to ADR 0014's explicit
reference-interpreter call-stack admission policy.

Source formatting uses the budget-preserving compact fallback of ADR0020 when
normal indentation or alias expansion would exceed the admitted 1 MiB source
budget. It retains the declared profile and epoch directive.

## Physical lines

Use LF or CRLF. Both compilers reject bare CR, VT, FF, U+001C through
U+001E, NEL, U+2028 and U+2029 as raw separators, including in comments.
Source maps bind the original bytes. JSON booleans and integers remain distinct.
