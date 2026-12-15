# 0028 — Interrupção por conclusão de DMA

O comando `ailig simulate-dma-irq-0.1 FILE` e o interpretador Python
`python -m ailig.device_memory_0_4 FILE` aceitam o mesmo [exemplo](../examples/m5_dma_irq.json)
em JSON canônico. A simulação é determinística e não acessa hardware.

O contrato `ailig.dma-irq-trace/0.1` contém um programa [DMA](0027-dma-handoff.md)
em `dma`, um vetor de 32 a 255, latência de 1 a 65535 e até 8192 ações em
`timeline`. O relógio começa em zero. Só `wait` avança o tempo por um número
positivo de ticks u32. Cada `advance` consome uma operação do programa validado.

A operação `complete.release` agenda uma interrupção para o instante atual
mais a latência. A interrupção fica pendente mesmo se o vetor estiver mascarado.
O vetor começa habilitado. As ações `mask` e `unmask` alternam seu estado.
A entrega exige vetor habilitado e evento pendente. A sequência obrigatória
`deliver`, `ack`, `return` usa o mesmo vetor e a época do ciclo, a partir
de zero. Até o retorno, o simulador bloqueia novos avanços do DMA.

O recibo vincula o histórico ao programa e ao recibo DMA por SHA-256.
O encerramento exige todas as operações consumidas, um atendimento completo
por ciclo e vetor habilitado. Filas concorrentes e prioridades ficam para outra etapa.
