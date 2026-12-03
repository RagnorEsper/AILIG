# AILIG Mutation Recovery Scan Record 0.1

Uma sessao de varredura descreve a observacao; o record duravel fixa tambem onde essa
observacao e valida. `context_sha256` e o hash canonico do dominio logico formado por
`mutation-states`, `mutation-transcripts` e `mutation-transcript-receipts`. Ele nao inclui
caminhos do host. `storage_epoch_sha256` deve ser exatamente o fingerprint final da
ultima tentativa da sessao, inclusive quando o retry termina esgotado.

`record_sha256` cobre schema, contexto, epoca e a sessao completa. O journal publica o
record por arquivo temporario sincronizado e hard link exclusivo. Replay identico e
idempotente; nome divergente, contexto/epoca adulterados, JSON parcial ou sessao invalida
falham fechados. A epoca e orientada a conteudo: estados byte-identicos compartilham a
mesma identidade observacional, sem alegar uma ordem temporal inexistente.
