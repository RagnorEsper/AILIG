# AILIG Project Manifest 0.3

Status: contrato bootstrap normativo para dependências.

O manifesto 0.3 mantém fontes, entry module e SemVer do formato 0.2 e adiciona a lista
ordenada `dependencies`. Cada dependência possui nome canônico e requisito `=X.Y.Z` ou
`^X.Y.Z`. Requisitos não selecionam builds durante compilação: apenas delimitam o que
um lockfile pode fixar.

O operador `^` segue os limites de compatibilidade SemVer: próximo major para versões
`>=1`, próximo minor para `0.x` e próximo patch para `0.0.x`. Esta primeira versão
aceita somente requisitos estáveis, sem prerelease ou build metadata. Dependências
duplicadas, autorreferência e ordem não canônica são rejeitadas.

Não existe dependência implícita, `latest`, consulta de rede ou execução de script de
pacote. O manifesto inteiro permanece hash-bound por `project_sha256`.
