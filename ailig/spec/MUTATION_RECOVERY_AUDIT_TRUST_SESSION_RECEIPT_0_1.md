# AILIG Mutation Recovery Audit Trust Session Receipt 0.1

Ao abrir uma sessao hash-pinned, o runtime pode emitir um recibo canonico contendo apenas
`policy_sha256` e as garantias fixas: `max_policy_bytes=65536`, `regular_file=true`,
`symlink_allowed=false`, `immutable_snapshot=true` e `read_only=true`.

O recibo nao contem caminho, nome de arquivo, usuario ou outra informacao do host.
`receipt_sha256` cobre todos os campos. Ele prova quais invariantes o runtime declarou ao
abrir a politica, mas nao substitui a politica incorporada nas avaliacoes, nao attesta o
host e nao concede autoridade de mutacao.
