# Especificacao de Bootstrap AILIG 0.1

Status: rascunho executavel, nao estavel.

Escopo: contrato historico da versao 0.1. O registro de operacoes 0.3 substitui
o registro 0.1 para o inventario atual; este documento continua descrevendo o
formato antigo. Consulte a [referencia consolidada](../../docs/AILIG_LANGUAGE_REFERENCE.md)
para distinguir compatibilidade, implementacao e lacunas dos perfis atuais.

O registro normativo legivel por maquina de tipos, operacoes e assinaturas e
`OPERATION_REGISTRY_0_1.json`. Listas reproduzidas em schemas sao artefatos de
intercambio e devem passar pelo teste automatico de sincronizacao.

## Artefatos

### Modulo AILIG-CIR

Um modulo contem identidade, perfil, capacidades declaradas, operacoes, pontos de
entrada e proveniencia. A ordem das chaves JSON nao possui significado. A ordem das
operacoes possui significado apenas quando expressa dependencias por IDs.

### Patch AILIG-G

Um patch referencia obrigatoriamente o SHA-256 canonico da base e contem operacoes
atomicas de grafo. A versao 0.1 aceita `add`, `replace` e `remove`. Aplicacao sobre
outra base deve falhar.

### Evidencia AILIG-Evidence

Uma evidencia registra evento, sujeito, estado, ator e pais causais. Evidencia prova
que um evento foi registrado; nao prova sozinha que a afirmacao e verdadeira.

## Canonicalizacao 0.1

1. Entrada e JSON UTF-8.
2. Chaves de objetos sao ordenadas por codigo Unicode.
3. Separadores nao contem espacos.
4. Strings preservam Unicode e escapes semanticamente equivalentes convergem.
5. Numeros de ponto flutuante sao proibidos no nucleo 0.1.
6. O hash e SHA-256 dos bytes UTF-8 da forma canonica.

A execucao do perfil puro e definida separadamente em `PURE_EXECUTION_0_1.md` e seu
resultado segue `schemas/execution.schema.json`. Nenhum outro perfil possui semantica
de execucao autorizada nesta versao.

Vinculos de valores, faixas inteiras e aciclicidade seguem
`WELL_FORMED_DATAFLOW_0_1.md`.

## Identificadores

IDs usam letras ASCII minusculas, digitos e os separadores `.`, `_` e `-`.
Devem comecar por letra e ter no maximo 96 caracteres. IDs de operacao sao unicos
dentro do modulo.

## Perfis iniciais

- `pure`: nenhuma capacidade ou efeito externo.
- `system`: servicos hospedados com capacidades explicitas.
- `boot`: ambiente sem runtime rico.
- `core`: primitivas futuras de kernel.
- `device`: hardware simulado ou futuro acesso controlado.
- `agent`: planos e ferramentas de IA.
- `web`: protocolos e servicos de rede.
- `compute`: CPU/GPU e paralelismo futuro.

## Operacoes iniciais

O campo `op` e um nome qualificado. Esta versao reserva:

- `const.int`
- `const.bool`
- `arith.add`
- `arith.sub`
- `arith.mul`
- `cmp.eq`
- `cmp.lt`
- `value.select`
- `result.return`
- `fs.read`
- `fs.write`
- `net.listen`
- `http.respond`
- `device.mmio.read`

Operacoes ainda nao reservadas sao recusadas pelo validador de referencia. Isso e
intencionalmente restritivo e sera ampliado por ADRs.

## Efeitos e capacidades

Efeitos externos sao objetos com `kind`, `mode` e `capability`. O `capability` deve
referenciar uma capacidade declarada no modulo e possuir direito compativel.

Modos de efeito:

- `read`: observacao sem mutacao declarada.
- `write`: mutacao reversivel ou versionada.
- `send`: informacao enviada para fora do dominio.
- `receive`: informacao recebida de fora do dominio.
- `irreversible`: efeito que exige politica superior.

Operacoes puras usam uma lista de efeitos vazia.

## Contratos

Contratos 0.1 sao predicados textuais estruturados por fase (`requires`, `ensures`)
e severidade. Eles ainda nao constituem uma linguagem de prova. O texto e tratado
como dado ate existir AILIG-Proof.

## Regras semanticas de bootstrap

- Todo `entrypoint` deve apontar para uma operacao existente.
- IDs de operacao nao se repetem.
- Um efeito deve referenciar capacidade existente.
- Perfil `pure` nao pode declarar capacidades nem efeitos.
- Operacoes `fs.*`, `net.*` e `device.*` exigem efeito/capacidade correspondente.
- Patches nao podem repetir alvos e `add` deve carregar um no.
- Evidencias concluidas exigem ao menos uma observacao.

## Evolucao

O schema e o validador formam um contrato de bootstrap. Quando divergirem, o corpus
e esta especificacao devem ser usados para decidir e registrar a correcao por ADR.
