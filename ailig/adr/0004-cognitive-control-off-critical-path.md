# ADR-0004: controle cognitivo fora do caminho critico

Status: aceita em 2026-07-20.

## Contexto

Inferencia de IA possui latencia e consumo de recursos variaveis. Rede, disco, audio,
watchdogs e drivers possuem deadlines que nao podem depender da conclusao de um prompt.
Colocar o modelo no loop sincrono de I/O faria indisponibilidade, pressao de memoria ou
um raciocinio longo degradarem a operacao basica do computador.

## Decisao

O CDBOS separa dois planos:

- o plano de execucao deterministico mantem kernel, drivers, I/O e servicos vitais;
- o plano cognitivo observa estado consolidado, publica intencoes e consome resultados.

A comunicacao entre eles usa requests tipados, filas limitadas, executores
supervisionados e evidencia append-only. A IA governa objetivos e configuracao, mas
nunca intercepta diretamente o caminho critico de pacote, interrupcao ou buffer.

AILIG devera representar prioridade, deadline, budget, timeout, cancelamento, retry,
lease, heartbeat, dependencia, backpressure e estado de tarefa. Esses campos nao
substituem autorizacao, capacidades ou verificacao deterministica.

## Consequencias

- O sistema basico continua operando se o modelo estiver lento, ausente ou falhar.
- Mutacoes cognitivas tornam-se assicronas e observaveis.
- Kernel e brokers reservam recursos independentemente do runtime de IA.
- Watchdogs e recuperacao nao dependem do modelo.
- eBPF, `io_uring`, cgroups e afinidade sao mecanismos opcionais por backend, nao parte
  obrigatoria da semantica normativa AILIG.
