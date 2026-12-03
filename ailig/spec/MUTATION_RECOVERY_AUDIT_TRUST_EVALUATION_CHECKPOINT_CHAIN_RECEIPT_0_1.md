# Compact audit trust checkpoint chain receipt 0.1

`ailig.mutation-recovery-audit-trust-evaluation-checkpoint-chain-receipt/0.1` records
the chain identity, explicit endpoints, terminal checkpoint, transition count, and a
canonical hash of the checkpoint path. It intentionally omits embedded transitions.

The builder accepts only a validated chain. Standalone validation checks canonical
identity and terminal/target consistency; verification against a supplied full chain
rebuilds the receipt and requires exact equality. Re-hashing altered compact fields does
not make the receipt match another chain.

`verified/read_only` describes verification performed during construction. The receipt
does not attest wall-clock time, choose a chain, grant trust, or authorize `apply`.
