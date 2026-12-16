# 0030 — Ordenação de memória para duas tarefas x86-64

O contrato [ailig.shared-tasks-x86-tso/0.1](../examples/m5_shared_tso.json)
usa os campos da [ADR 0026](0026-shared-tasks-and-device-traces.md).
O identificador distinto mantém a validação estrita do contrato SeqCst.
A API Python `lower_shared` gera as duas sequências da ABI especializada.
As ordens, inclusive a de falha explícita do CAS, seguem as regras do backend.

O modelo cobre duas tarefas e uma ou duas células u64 alinhadas de memória
write-back. Cada tarefa tem uma fila FIFO de escritas relaxed ou release.
Uma leitura relaxed ou acquire consulta a última escrita local pendente no
endereço e depois a memória global. Cada publicação retira a cabeça da fila.
O backend atual emite MFENCE, XCHG ou operações travadas nas demais sequências.
O modelo exige fila local vazia antes dessas operações, inclusive antes de
uma leitura SeqCst. A atualização atômica é indivisível no modelo de valores.
As duas filas devem estar vazias ao término.

A API `explore_shared` percorre estados por profundidade, agrega multiplicidades
e conserva uma sequência testemunha por resultado. Os eventos step0 e step1
avançam tarefas. flush0 e flush1 publicam escritas. Os limites de entrada da
ADR 0026 permanecem e a exploração rejeita mais de 65536 estados. Contagens
descrevem caminhos abstratos e não estimam probabilidades.

O teste nativo vincula os hashes do CIR aos objetos e compara observações com
o conjunto permitido em SeqCst, release/acquire, relaxed e relaxed com barreira.
O resultado duplo zero é permitido nos dois casos sem barreira com escritas
enfileiradas. A amostragem não precisa observar todos os resultados possíveis.
A evidência é específica deste backend e exclui MMIO, DMA e outros alvos.
