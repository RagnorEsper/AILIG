# ADR-0002: autoridade deterministica sobre propostas de IA

Status: aceita em 2026-07-18.

## Contexto

Modelos atuais podem produzir codigo util, mas continuam probabilisticos. Gramatica
restrita garante forma, nao corretude semantica nem autorizacao.

## Decisao

Codex e futuras IAs emitem somente propostas AILIG-Graph/Patch. Parser, canonicalizador,
verificadores, compiladores, politicas, testes e loaders deterministas decidem se um
artefato pode executar. O modelo nunca concede a propria capacidade.

## Consequencias

- Diagnosticos precisam ser estruturados para permitir reparo iterativo.
- Operacoes desconhecidas falham fechadas.
- Recuperacao permanece disponivel sem o modelo.
- O protocolo pode trocar Codex por outro modelo sem trocar a semantica do sistema.
