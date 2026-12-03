# AILIG Mutation Recovery Simulation Attestation 0.1

A attestacao e opcional e separada do checkpoint. Ela incorpora o audit completo,
`algorithm=ed25519`, a chave publica do attestador, `read_only=true` e uma assinatura
sobre schema, audit, algoritmo, chave e flag read-only. `attestation_sha256` cobre tambem
a assinatura.

O bootstrap apenas monta e verifica attestacoes: nao gera, armazena nem importa chaves
privadas. Sem attestacao, o checkpoint continua autoconsistente e utilizavel localmente;
com ela, um operador pode associar confianca externa a exatamente um `audit_sha256`.
Assinatura valida confirma autoria/integridade segundo a chave fornecida, mas nao cria
principal aceito, ticket, autorizacao ou capacidade de `apply`.
