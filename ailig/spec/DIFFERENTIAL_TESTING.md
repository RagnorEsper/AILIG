# Teste diferencial AILIG 0.1

## Finalidade

O corpus versionado cobre exemplos legiveis e revisaveis. A campanha diferencial
gera adicionalmente 100 casos determinísticos em diretorio temporario e exige que os
validadores Python e Rust:

1. produzam a mesma decisao para cada artefato;
2. aceitem os 20 casos positivos esperados;
3. rejeitem os 80 casos negativos esperados.

```powershell
python -m ailig.differential
```

Nao ha aleatoriedade, rede ou dependencia de horario. Os casos variam modulos puros,
filesystem, dispositivos, patches e evidencias e injetam falhas de schema, IDs,
perfis, tipos, operacoes, capacidades, efeitos, referencias, entrypoints, hashes,
duplicacoes e causalidade.

## Primeiro resultado

A primeira execucao encontrou 12 divergencias reais: o Rust ainda aceitava listas
duplicadas em `expected_effects`, `requested_evidence` e `parents`. Depois da correcao,
os dois validadores concordaram nos 100 casos, sem falha de expectativa.

## Limite do gate

Esta campanha nao substitui o corpus planejado de 100 tarefas semanticamente distintas.
Variantes geradas exercitam regras, mas nao representam 100 programas completos. O
gate da Etapa 0 continua aberto ate existirem tarefas revisadas cobrindo os perfis,
transacoes e fluxos reais do CDBOS.
