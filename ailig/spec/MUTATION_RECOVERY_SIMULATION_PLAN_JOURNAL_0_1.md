# AILIG Mutation Recovery Simulation Plan Journal 0.1

Planos simulados validados sao armazenados em
`mutation-recovery-simulation-plans/<plan_sha256>.json`. A publicacao grava bytes
canonicos em arquivo temporario, sincroniza o descritor e cria o nome final por hard link
exclusivo. O arquivo temporario e removido em sucesso ou falha.

Replay byte-identico retorna `created=false`. Um nome final existente so e aceito depois
de leitura e validacao completas; conteudo diferente, JSON parcial, hash divergente ou
plano mutante falham fechados. A recuperacao valida todos os arquivos antes de devolve-los
em ordem de identidade e nunca executa as recomendacoes contidas nos planos.
