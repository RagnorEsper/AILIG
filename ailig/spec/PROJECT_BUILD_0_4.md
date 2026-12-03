# AILIG project build 0.4

Status: bootstrap estável e implementado independentemente em Python e Rust.

## Finalidade

`ailig.project-build/0.4` torna um projeto com dependências transitivas um artefato
autocontido, reproduzível e executável sem as fontes, manifests ou package store.
O formato 0.3 continua sendo usado quando todas as dependências diretas são builds
0.2; o formato 0.4 é selecionado quando qualquer dependência já incorpora seu
próprio grafo.

## Inventário canônico

`packages` é ordenado por nome e contém, para cada pacote alcançável:

- `name`, `version` e `build_sha256`;
- `direct`, verdadeiro somente para uma dependência do lock raiz;
- `dependencies`, lista ordenada dos nomes diretamente usados pelo pacote.

O linker valida recursivamente builds 0.2, 0.3 e 0.4, deduplica ocorrências com o
mesmo nome e hash e recusa o mesmo nome ligado a hashes diferentes. O nome do
projeto raiz não pode reaparecer no grafo. O limite é 256 pacotes e profundidade
máxima 32, com falha fechada.

## Ligação e portabilidade

As fontes incorporadas são recompiladas sob `deps/<pacote>/<caminho>`. A compilação
gera interface, corpos tipados, símbolos e source map verificáveis. O hash do build
cobre o projeto, lock, fontes, dependências incorporadas, inventário e todos os
produtos compilados. A validação recompila o conjunto e exige igualdade integral.

Python e Rust devem produzir bytes JSON canônicos e hashes idênticos. `check`,
`build`, `run` e `test` usam o lock imutável e `--store`; `exec` usa somente o
artefato final.
