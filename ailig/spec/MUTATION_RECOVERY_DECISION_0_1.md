# AILIG Mutation Recovery Decision 0.1

A decisao e somente leitura e aceita exclusivamente uma
`ailig.mutation-recovery-scan-selection/0.1` valida. Ela nunca recebe um inventario
isolado nem consulta o journal por conta propria.

`ready/stable_inventory` exige ao menos um record, todas as sessions estaveis e o mesmo
`inventory_sha256`. A decisao inclui o inventario comum e todos os `record_sha256s`
ordenados. `blocked` nao inclui inventario e distingue `no_matching_record`,
`unstable_scan` e `conflicting_inventory`. O hash da selecao e incorporado ao
`decision_sha256`, impedindo trocar contexto ou epoca depois da decisao.

Este artefato nao planeja, autoriza nem executa reparo. Ele apenas declara se a evidencia
observacional vinculada e coerente o bastante para uma futura etapa de planejamento.
