# Modelo de ameacas AILIG 0.1

## Ativos

- semantica normativa, schemas e validadores;
- hashes, evidencias e historico causal;
- capacidades concedidas a programas e agentes;
- workspace, builds, dispositivos e mecanismo de recuperacao;
- fronteiras de compatibilidade com Linux, Windows, rede e firmware.

## Adversarios e falhas consideradas

- proposta incorreta ou maliciosa gerada por modelo;
- entrada AILIG criada manualmente para explorar parser, checker ou runtime;
- dependencia, corpus ou backend comprometido;
- evidencia antiga, truncada, forjada ou aplicada a outra base;
- confusao de tipos/capacidades e efeitos omitidos;
- build nao reproduzivel, colisao de nomes e divergencia entre validadores;
- perda de energia ou falha durante promocao/rollback;
- componente legado hostil executado por adaptador.
- starvation de kernel/broker causado por inferencia ou tarefa longa;
- fila ilimitada, flood de intencoes e backpressure omitido;
- deadline/lease reaplicado em outra epoca ou boot;
- heartbeat ausente interpretado incorretamente como prova de falha;
- resumo de observabilidade que omite perda, truncamento ou fontes.

## Fronteiras de confianca

Modelos, prompts, rede, pacotes e programas legados sao nao confiaveis. Schemas e o
validador Python atual reduzem erros, mas tambem nao formam a TCB final. A autoridade
futura exige dois validadores independentes, loader minimo, hashes canonicos, politica
de capacidades e recuperacao testada sem IA.

## Controles 0.1

- formato fail-closed, sem campos ou operacoes desconhecidas;
- nenhum numero de ponto flutuante na forma canonica inicial;
- patch preso ao SHA-256 exato da base;
- capacidades declaradas e compatibilidade de direito/efeito verificada;
- referencias de dados e entrypoints verificados;
- evidencias `passed` exigem observacoes estruturadas;
- corpus negativo mantido junto da especificacao.

## Fora de garantia nesta fase

- resistencia criptografica a maquina quantica;
- prova formal do validador Python;
- isolamento de runtime, seguranca de backends ou codigo de kernel;
- autenticidade: SHA-256 fornece integridade, nao identidade ou assinatura;
- rollback de efeitos fisicos irreversiveis.

## Gates antes de executar efeitos reais

1. fuzzing e limites explicitos de recurso;
2. segundo validador independente e testes diferenciais;
3. manifesto assinado e politica de revogacao;
4. runtime hospedado isolado e journal transacional;
5. recuperacao por geracao anterior testada sem modelo;
6. revisao de ameacas especifica por perfil (`web`, `device`, `boot`, `agent`).
7. testes de saturacao provando que inferencia e tarefas nao bloqueiam servicos vitais;
8. budgets, filas e epocas canonicas antes de controle autonomo prolongado.
