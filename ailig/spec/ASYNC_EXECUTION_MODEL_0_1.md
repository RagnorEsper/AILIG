# Modelo de execucao assincrona AILIG - direcao 0.1

Status: requisito arquitetural; schemas executaveis ainda serao introduzidos por gates.

## Invariante central

Nenhuma inferencia, chamada MCP ou decisao de agente pode bloquear o caminho critico de
I/O. O plano cognitivo publica intencoes; executores deterministas controlam filas,
deadlines, recursos e adaptadores de hardware.

## Ciclo minimo futuro

```text
proposed -> queued -> running -> completed | failed | cancelled | expired
```

Cada transicao deve ser causal, canonicalizavel e append-only. Reexecucao usa chave de
idempotencia. O executor limita saida, tempo e recursos e produz evidencia mesmo quando
o agente nao esta disponivel.

## Campos a especificar

- `priority`: classe discreta, nunca prioridade arbitraria de kernel;
- `deadline`: limite monotono relativo a uma epoca explicitamente registrada;
- `budget`: CPU, memoria, bytes de I/O e tamanho de saida;
- `timeout` e `cancellation`: encerramento deterministico e observavel;
- `retry`: politica limitada com backoff e numero maximo de tentativas;
- `lease` e `heartbeat`: ausencia leva primeiro a `suspected-lost`; o supervisor confirma
  processo/canal antes de cancelar ou recuperar;
- `dependencies`: hashes e politica explicita (`require-success`, `require-completion`,
  `optional`, `continue-on-failure` ou `cancel-with-parent`);
- `queue_capacity` e `backpressure`: `accepted`, `deferred`, `rejected-capacity`,
  `rejected-budget` ou `queue-expired`, com capacidade reservada para recuperacao;
- `criticality`: separa servico vital, infraestrutura e trabalho cognitivo.

`resource-budget` nao integra nem substitui ticket de autoridade. Afinidade fisica,
nomes de cgroups e detalhes do host ficam no adaptador de backend.

## Gates

1. Definir schemas somente leitura de intent, task e outcome.
2. Implementar validador Python/Rust e corpus negativo.
3. Provar fila limitada e idempotencia em memoria.
4. Persistir transicoes e recuperar apos crash.
5. Medir starvation com inferencia saturando CPU/memoria.
6. Aplicar cgroups v2/afinidade apenas apos medir o hardware alvo.
7. Avaliar `io_uring` ou eBPF somente quando um benchmark demonstrar necessidade.

Primeiro contrato concluido: `ailig.resource-budget/0.1`, portatil, finito, hard e sem
autoridade. Segundo contrato concluido: `ailig.async-task/0.1`, proposta imutavel que
referencia o budget por hash, idempotencia e dependencias, ainda sem admissao ou efeito.
Terceiro gate concluido: `ailig.executor-capacity/0.1` registra uma observacao finita da
capacidade e reserva da fila; `ailig.task-admission/0.1` decide de forma pura
`accepted|deferred|rejected-budget`, sem enfileirar, autorizar ou aplicar. Schedule e
transicao duravel permanecem contratos separados.
Quarto contrato concluido: `ailig.task-schedule/0.1` expressa elegibilidade/deadline
monotonicos por epoca, classes finitas de prioridade/criticalidade e cancelamento,
tambem sem enfileirar ou conceder autoridade.
`ailig.task-admission/0.2` agora vincula esse schedule e a observacao monotona da mesma
epoca da capacidade, adiando trabalho precoce e rejeitando expirado sem ler wall clock.
`ailig.task-queue-entry/0.1` materializa `proposed -> queued` num journal append-only
indexado pela idempotencia. Replay igual e estavel; conflito falha fechado; queued ainda
nao concede autoridade nem inicia processo.
`ailig.task-queue-inventory/0.1` valida e pareia todas as entradas com schedules exatos,
ordena por identidade e contabiliza criticalidade. Ordem do filesystem nao influencia
politica e o inventario nao seleciona nem remove trabalho.
`ailig.task-queue-selection/0.1` seleciona puramente candidatos elegiveis: recovery
primeiro e, nos demais, prioridade com burst limitado e alivio background. Estado de
fairness e entrada explicita; a selecao nao faz dequeue nem autoriza execucao.
`ailig.task-queue-claim/0.1` persiste `queued -> claimed`, lease e fairness numa cadeia
append-only sequencial. Replay identico e aceito; predecessor, dupla reserva ou corrida
de sequencia falham fechados; nenhum processo e iniciado.
`ailig.task-queue-claim-inventory/0.1` valida toda a cadeia e classifica leases
`active|expired|stale-epoch`. Offsets de epocas diferentes nunca sao comparados.
`ailig.task-start-request/0.1` liga claim ativo a um recibo single-use de autoridade
`task.start` no executor exato. O pedido e autorizado, mas mantem `start=false`; apenas
evidencia posterior do backend pode declarar `running`.
`task-backend-start-evidence/0.1` liga observacao externa e identidades de processo/canal
a lease; somente `task-running-receipt/0.1` composto declara `running/start=true`.
Journals separados preservam request, evidencia e receipt em ordem causal e recuperam
estados `requested|observed|running` sem inferir sucesso de um predecessor isolado.
Atestacao Ed25519 liga a evidencia integral a uma chave de backend; validade da
assinatura e separada da futura politica que decide se a chave e confiavel.
Policy/evaluation por executor tornam essa decisao explicita: somente chave listada no
executor correto resulta `trusted`; demais assinaturas validas sao `untrusted`.
`task-running-receipt/0.2` fecha o vinculo: somente attestation e evaluation trusted
exatas podem declarar o caminho novo como running confiavel.

Este modelo nao concede capacidades. Tickets, precondicoes e politicas de autoridade
continuam obrigatorios para qualquer efeito.
