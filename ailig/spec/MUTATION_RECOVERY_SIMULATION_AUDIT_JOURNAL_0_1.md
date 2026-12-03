# AILIG Mutation Recovery Simulation Audit Journal 0.1

Checkpoints de auditoria sao publicados em
`mutation-recovery-simulation-audits/<audit_sha256>.json` por arquivo temporario
sincronizado e hard link exclusivo. Antes do checkpoint, todo o journal de recibos e
recuperado e validado; o audit resultante incorpora exatamente os recibos selecionados.

Replay byte-identico e idempotente. Recuperacao ordena por identidade e falha fechada
diante de JSON parcial, nome divergente, hash invalido ou conflito. O checkpoint preserva
`read_only=true`: persistir um resultado `verified` registra evidencia, mas nao cria
ticket, autorizacao, intent de commit ou capacidade de `apply`.
