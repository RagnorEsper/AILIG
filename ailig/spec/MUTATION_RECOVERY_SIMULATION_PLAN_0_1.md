# AILIG Mutation Recovery Simulation Plan 0.1

O plano incorpora integralmente uma `ailig.mutation-recovery-decision/0.1` valida. O
validador recalcula seus alvos a partir do inventario dessa decisao; inventarios avulsos,
alvos adicionados e alteracoes posteriores da decisao sao rejeitados.

Uma decisao `ready` produz `planned/stable_inventory`. Entradas `complete` nao geram
acao; `incomplete` gera somente `inspect_missing_artifacts`; `corrupt` gera somente
`quarantine_candidate`. Entradas de armazenamento invalidas sao contabilizadas, mas nao
viram alvos sem identidade. Uma decisao `blocked` preserva o motivo, exige alvos vazios e
zera a contagem operacional.

`apply=false` e `changed=false` sao invariantes. Recomendacoes sao rotulos para futura
analise/planejamento autorizado: este artefato nao move, repara, exclui ou quarentena
arquivos e nao concede autoridade a um executor.
