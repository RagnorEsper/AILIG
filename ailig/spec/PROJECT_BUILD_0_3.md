# AILIG Project Build 0.3

Status: contrato bootstrap normativo para pacotes ligados.

`ailig build PROJECT --store STORE` exige manifesto 0.3 e `ailig-lock.json`. Cada build
fixado é relido pelo nome e hash integral, validado como `ailig.project-build/0.2` e
comparado a nome/versão/hash do lock. Builds ausentes ou alterados falham antes da
compilação.

As fontes locais e as fontes autocontidas das dependências são recompiladas juntas. Os
caminhos de proveniência usam `deps/NAME/PATH`; o prefixo `deps/` é reservado para
dependências. Módulos duplicados, imports privados, ciclos e símbolos ausentes são
rejeitados pelo compilador multifonte.

O artefato `ailig.project-build/0.3` incorpora manifesto, lock, fontes locais, builds de
dependência, CIR ligada, symbol map e source map. Assim, `ailig exec` funciona após a
remoção do projeto e do store. A validação recompila tudo e confere `build_sha256` em
implementações independentes Python e Rust.

Esta versão aceita dependências diretas cujo build seja 0.2. Dependências transitivas
serão habilitadas somente com grafo e flattening canônicos; nunca serão descobertas
implicitamente.

`ailig check/run/test PROJECT --store STORE` usam a mesma construção em memória.
`check` não executa, `run` executa o entrypoint e `test` emite o relatório hash-bound
0.2 contra o build 0.3. Nenhum deles atualiza o lock ou seleciona outra versão.
