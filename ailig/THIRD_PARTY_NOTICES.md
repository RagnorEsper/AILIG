# Avisos de terceiros da AILIG

O arquivo [LICENSE](LICENSE) cobre materiais próprios da AILIG.
A atribuição do projeto consta em [NOTICE](NOTICE). Cada
componente de terceiro conserva seus próprios termos.

Os pacotes experimentais incluem `metadata/third-party-cargo.json` e os
textos originais coletados em `licenses/`. O relatório usa as dependências
normais com as features padrão da toolchain Rust, resolvidas pelo
`Cargo.lock` e filtradas pelo target. Um pacote com `review_required` exige
verificação manual do texto ou da declaração ausente. Expressões SPDX são
copiadas da origem, inclusive alternativas e exceções.

## Escopo por alvo

| Alvo | Evidência Cargo | Pendência para distribuição pública |
|---|---|---|
| x86_64-unknown-linux-gnu | Resolução Cargo específica do alvo | Conferir binários, Rust sysroot, glibc e demais componentes nativos efetivamente incorporados ou distribuídos |
| x86_64-pc-windows-msvc | Resolução Cargo específica do alvo | Conferir binários e permissões de redistribuição da variante MSVC, incluindo o CRT estático usado no workflow |
| x86_64-pc-windows-gnu | Resolução Cargo específica do alvo | Conferir uma build real e os componentes de runtime MinGW/GNU efetivamente incorporados ou distribuídos |

O inventário Cargo identifica candidatos a aviso. A revisão da
distribuição exige inspeção dos binários e dos arquivos efetivamente
enviados. O relatório Cargo cobre somente o grafo de pacotes.
Python, jsonschema, GNU assembler e GNU linker são dependências de
ambiente ou desenvolvimento fora dos ZIPs atuais.

Gere os inventários com `python -m ailig.packaging.third_party TARGET OUT`
a partir da raiz do checkout, com a toolchain Cargo do projeto.

## Evidências nativas do M9

Os ZIPs de Linux GNU e Windows MSVC incluem o arquivo de atribuições
da biblioteca padrão e os textos da toolchain em `metadata/rust/`.
O relatório de CI `runtime.json` identifica arquivos estáticos por hash,
origem e versão e registra as bibliotecas observadas durante as sondas.
A revisão de redistribuição pública permanece separada da identificação
técnica, inclusive para o CRT estático do MSVC.
