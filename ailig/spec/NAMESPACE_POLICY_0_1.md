# Namespace Policy 0.1

`ailig.namespace-policy/0.1` descreve, sem aplicar, uma politica para um namespace.

- `namespace` e `owner` usam identificadores AILIG path-safe;
- `capabilities` e lista ordenada/unica, limitada inicialmente a `namespace.read` e
  `quota.evaluate`;
- `policy_sha256` identifica canonicamente os demais campos.

O artefato nao prova identidade nem concede permissao. Persistencia e posterior
enforcement devem vincular a politica a namespace existente e exigir identidade
autenticada, ticket de autorizacao e journal verificavel. Nenhuma capability de escrita,
exclusao, disco, boot ou firmware faz parte desta versao.

O prototipo persiste mapas ordenados em `refs/namespace-policies.json`. A gravacao exige
namespace existente, nome coincidente e artefato valido; Python/Rust compartilham os
mesmos bytes. O registro integra `state_sha256`, mas continua sem enforcement.
