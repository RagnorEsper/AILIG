# 0029 — Filas DMA e arbitragem de interrupções

O [programa de referência](../examples/m5_dma_queues.json) usa o contrato
`ailig.dma-queues/0.1`. Execute com `ailig simulate-dma-queues-0.1 FILE`
ou `python -m ailig.device_memory_0_4 FILE` em JSON canônico.

Cada uma das 1 a 8 filas em `queues` tem um vetor exclusivo, prioridade u8,
latência e programa DMA com buffer privado. Cada fila executa um ciclo por vez.
O relógio é comum. Em `timeline`, apenas `wait` se aplica a todas as filas.
As demais ações indicam o vetor. O limite é de 8192 ações globais e 16384
ações após distribuir as esperas. Cada projeção segue a [ADR 0028](0028-dma-irq.md).

A cada entrega, vence a menor prioridade numérica entre as interrupções
pendentes habilitadas. O menor vetor desempata. O atendimento é exclusivo até
o retorno, sem preempção. As outras filas podem progredir durante o atendimento.
Um evento mascarado continua pendente. O modelo não garante ausência de inanição.

O recibo contém o hash do programa, entregas em ordem temporal, estado final,
contagem de entregas e hash do recibo local por vetor em ordem crescente.
O modelo simula concorrência determinística sem acessar dispositivos físicos.
