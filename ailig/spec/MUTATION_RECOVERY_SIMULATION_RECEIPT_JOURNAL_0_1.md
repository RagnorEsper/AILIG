# AILIG Mutation Recovery Simulation Receipt Journal 0.1

Recibos autocontidos sao publicados em
`mutation-recovery-simulation-receipts/<receipt_sha256>.json` pelo mesmo protocolo
temporario sincronizado e hard link exclusivo dos demais journals.

Os recibos `created=true` e `created=false` do mesmo plano possuem hashes diferentes e
coexistem como dois fatos auditaveis. Repetir qualquer um deles e idempotente. Recuperacao
ordena por identidade e valida cada plano incorporado; arquivo parcial, nome divergente,
hash adulterado ou conflito bloqueia todo o resultado sem executar recomendacoes.
