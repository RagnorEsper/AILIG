# ADR-0005: separar autoridade, recursos e escalonamento

Status: aceita em 2026-07-20.

## Contexto

Um ticket responde se uma operacao pode ocorrer. Ele nao deve simultaneamente definir
quanto a tarefa consome, quando executa ou como dependentes reagem a falhas. Misturar
essas responsabilidades amplia a TCB, dificulta portabilidade e transforma ajustes de
desempenho em alteracoes de autoridade.

## Decisao

AILIG manterá contratos distintos e ligados por hash:

- `authorization`: quem pode executar qual efeito e sobre qual alvo;
- `task`: operacao, argumentos, dependencias e identidade idempotente;
- `resource-budget`: limites portateis de tempo, memoria, processos, I/O e saida;
- `schedule`: classe de criticidade, prioridade discreta, fila e deadline;
- `outcome`: estado terminal e evidencia observada.

O ticket autoriza hashes exatos desses contratos. Nenhum orçamento concede capacidade;
nenhuma prioridade ignora politica; nenhum resultado posterior amplia o ticket original.

## Consequencias

- Backends podem mapear budgets para cgroups, Job Objects ou VMs sem alterar AILIG.
- Afinidade de CPU e nomes de controladores Linux ficam fora do nucleo portatil.
- Mudancas de budget ou schedule produzem novas identidades e nova autorizacao quando
  o efeito protegido assim exigir.
- Validadores podem provar cada responsabilidade isoladamente antes da composicao.
