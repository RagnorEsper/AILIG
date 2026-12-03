# AILIG Mutation Recovery Simulation Audit 0.1

O auditor recebe uma identidade de plano e um conjunto integralmente validado de recibos.
Ele seleciona somente recibos cujo plano incorporado tenha essa identidade, ordena por
`receipt_sha256` e incorpora os recibos selecionados ao resumo.

Exatamente um recibo `created=true` e necessario para `verified`. Sem replay, o motivo e
`creation_only`; com o unico replay canonico, `creation_and_replay`. Replay sem criacao
produz `blocked/missing_creation`; ausencia total produz `blocked/no_receipts`. Mais de um
recibo de qualquer classe e ambiguo e falha fechado. O resumo e `read_only=true`, possui
`audit_sha256` e nao reabre nem executa o plano.
