# Persistent temporal-memory loop invariant 0.4

The invariant plan supplies a complete initial state for every region and loan in a
structured memory schedule. The static path/call analyzer starts each entrypoint from
that state instead of an empty memory model. Every exit must reproduce it exactly:
region lifecycle, initialization and loan state.

All incoming paths are still compared before shared-block events. Thus equal branch
outputs cannot hide a path-specific release, and paths that agree after changing an
initialization bit still fail because they differ from the declared invariant.
Python and Rust produce the same proof and reject the same violations.
