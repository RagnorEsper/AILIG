# AILIG Mutation Recovery Audit Trust 0.1

`ailig.mutation-recovery-audit-trust-policy/0.1` e uma allowlist local, canonica e
somente leitura de chaves publicas Ed25519. Ela possui identidade propria, aceita lista
vazia e nao contem principals, audiencias, acoes ou permissoes.

`ailig.mutation-recovery-audit-trust-evaluation/0.1` incorpora politica e attestacao
validas. Chave presente produz `trusted/key_allowlisted`; assinatura valida de chave
ausente produz `untrusted/key_not_allowlisted`. Assinatura invalida continua sendo erro,
nao `untrusted`. A avaliacao e hash-bound e `read_only=true`; confianca de auditoria nao
se converte em ticket, autorizacao, commit ou `apply`.
