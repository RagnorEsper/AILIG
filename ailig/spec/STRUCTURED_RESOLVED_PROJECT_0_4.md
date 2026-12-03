# Structured resolved project workflow 0.4

This workflow is the hermetic boundary from semantic dependency requirements to an
executable structured AILIG build. It accepts a root manifest and exact source,
sorted requirements, an immutable release registry, and a content-addressed store.

The operation deterministically solves the complete SemVer graph, validates the
result by replay, converts it to the runtime lock, loads and validates every selected
artifact, links the closed package graph, and produces the existing reproducible
locked build. Missing, corrupted, substituted, conflicting, or cyclic inputs fail
before an executable build exists.

`ailig.resolved-structured-project-build/0.4` embeds the full transitive lock and the
portable locked build. `resolved_build_sha256` covers both. Tests produce
`ailig.resolved-structured-project-test-report/0.4`, bind the resolved build identity,
and embed the declarative linked test report.

Python and Rust implement the pipeline independently. Their CLI-visible build and
test documents must be canonically identical for the same inputs.
