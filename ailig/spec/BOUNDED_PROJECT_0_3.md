# Bounded AILIG project 0.3

Status: implemented with independent Python/Rust parity.

`ailig.bounded-project/0.3` is the first project contract whose language is AILIG
0.3. It declares one normalized source, a pure exported entrypoint and a mandatory
maximum live-capacity budget. Versioned hashes make the manifest immutable.

The reproducible build recompiles the exact UTF-8 source and embeds its interface,
function bodies and hash-bound source map. Validation independently repeats that
compilation and rejects any changed source, CIR member, location, budget or identity.
The legacy `ailig.project/0.3` contract remains language 0.2 and is not reinterpreted.

Bounded test cases bind arbitrary raw arguments and expected values. The runner uses
the project's declared resource limit and records the total outcome hash for every
case. Expected mismatches become failed report cases; malformed projects and tests
fail closed. Reports and builds are byte-semantically identical in Python and Rust.

This build intentionally retains source for reproducibility. The next artifact gate
will derive a source-free runtime package containing only validated CIR, provenance
hashes and the declared execution policy.

