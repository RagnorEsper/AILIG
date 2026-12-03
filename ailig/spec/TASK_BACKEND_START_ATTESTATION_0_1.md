# Backend start attestation 0.1

`ailig.task-backend-start-attestation/0.1` wraps exact backend start evidence in an
Ed25519 signature. The signed canonical message binds schema, complete evidence,
algorithm, public key, and read-only status.

Python and the independent Rust validator verify the signature before accepting the
artifact. Any change to request, claim, process, control channel, epoch, time, or
observation invalidates it. Signature validity proves possession of the private key;
a separate trust policy must decide whether that public key represents an accepted
backend.
