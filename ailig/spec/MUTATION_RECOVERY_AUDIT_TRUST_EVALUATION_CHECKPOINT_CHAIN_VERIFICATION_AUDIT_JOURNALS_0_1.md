# Verification audit journals 0.1

Requests and results live in separate append-only directories and are published by
fsynced temporary file plus exclusive hard link. Replaying identical content is
idempotent; conflicts and partial files fail closed.

Requests are keyed by `request_sha256`. Results are also keyed by `request_sha256`, so
there can be at most one result for a request. A result is accepted only when the exact
request is already durable and its selected `verification_sha256` matches. Persistence
does not add authority: all stored artifacts remain read-only and non-applying.
