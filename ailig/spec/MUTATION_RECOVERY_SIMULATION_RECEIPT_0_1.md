# AILIG Mutation Recovery Simulation Receipt 0.1

O recibo incorpora integralmente o plano simulado validado e registra o resultado da
publicacao com `created=true|false`. `persisted=true`, `apply=false` e `changed=false`
sao invariantes cobertas por `receipt_sha256`.

Criacao e replay do mesmo plano produzem dois recibos canonicos distintos apenas pelo
campo `created`; ambos carregam exatamente o mesmo `plan_sha256` e conteudo do plano. Por
ser autocontido, o recibo pode ser validado sem abrir novamente o journal. Essa validacao
prova a integridade da declaracao, nao executa recomendacoes e nao substitui uma futura
politica de retencao ou attestacao externa do armazenamento.
