# Politica de proveniencia e licencas AILIG 0.x

## Regra de entrada

Todo codigo, schema, corpus, modelo, especificacao ou binario incorporado ao AILIG
deve ter origem e licenca identificaveis antes do merge. Material sem origem conhecida
fica apenas em quarentena e nao integra builds oficiais.

## Classes aceitas

- `native`: criado no projeto CDBOS; licenca declarada no artefato ou repositorio.
- `derived`: adaptado de fonte identificada; registra URL/commit, licenca, arquivos e
  natureza das modificacoes.
- `generated`: produzido por ferramenta ou IA; registra gerador, versao, prompt ou
  entrada reproduzivel quando aplicavel e revisao responsavel.
- `binary`: redistribuicao permitida e acompanhada de hash, versao, fornecedor e
  termos aplicaveis.

## Requisitos minimos

1. SPDX quando existir identificador aplicavel.
2. Hash criptografico para fontes fixadas e binarios.
3. Commit ou versao imutavel; referencias flutuantes nao sao prova de origem.
4. Lista das alteracoes locais em material derivado.
5. Separacao entre inspiracao conceitual e copia de codigo.
6. Revisao especifica para copyleft, patentes, marcas, firmware e datasets.

## Licencas e compatibilidade

Licencas permissivas nao sao automaticamente compativeis com todos os destinos.
Copyleft nao e proibido, mas deve ficar em componente com fronteira e obrigacoes
documentadas. Codigo incompatível com o destino pretendido nao sera copiado; a equipe
pode criar implementacao limpa baseada somente em especificacoes publicas.

## Evidencia

O formato de modulo 0.1 ja exige `provenance.author`, `provenance.license` e
`provenance.source`. Antes da AILIG 0.5 esses campos evoluirao para manifesto
enderecado por conteudo, incluindo dependencias e cadeia de geracao.

## Segredos e dados pessoais

Credenciais, tokens, conversas privadas e dados pessoais nao sao material de treino ou
corpus por padrao. Qualquer excecao exige consentimento, minimizacao e mecanismo de
remocao. Segredos nunca entram em proveniencia, logs ou hashes publicados.
