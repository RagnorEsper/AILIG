# Structured dependency solver 0.4

Package releases use stable `major.minor.patch` versions, an artifact SHA-256 and sorted
dependency requirements. Constraints are exact (`=1.2.3`) or caret (`^1.2.3`), including
SemVer-compatible zero-major boundaries.

Resolution is offline, deterministic and backtracking. Candidates are attempted from
highest to lowest version; every transitive constraint belongs to the exact release that
introduced it. A later incompatibility backtracks earlier choices rather than retaining
stale constraints. Missing releases, unsatisfiable intersections, duplicate releases and
dependency cycles fail explicitly.

Lock 0.4 records the complete sorted closure with selected version, release identity,
artifact identity, outgoing dependency names and all active constraints. Python and Rust
must produce identical locks independently of registry input order. A validated 0.4 lock
can be flattened to the runtime/store lock 0.3 without resolving versions again.
