# ADR 0025 · Compartilhamento de células sob consistência sequencial

15/12/2026 · Candidato experimental do M5 para Linux x86-64.

O [modelo de referência](../shared_memory_0_4.py) recebe duas fontes
de sequência atômica freestanding, uma lista com os valores iniciais
de uma ou duas células distintas e dois argumentos u64. O proprietário
inicializa as células antes da publicação. Durante a fase compartilhada
ele mantém a alocação viva, sem acesso comum, liberação ou reutilização.
As tarefas podem usar apenas o conjunto atômico especializado e suas
operações escalares locais. As duas precisam terminar a fase antes que
o proprietário volte a usar as células. A fixture usa barreiras entre
rodadas e aguarda as duas threads antes de destruir a barreira.

A política exige seq_cst inclusive na falha de CAS. Cada operação é
um passo indivisível do modelo. O enumerador intercala as duas listas
preservando a ordem de cada tarefa. Um fetch lógico representa uma
operação concluída mesmo quando a máquina usa várias tentativas.
Cada resultado registra valores das tarefas, estado final, multiplicidade
e uma sequência testemunha de índices 0 e 1. A multiplicidade conta
intercalações e não estima probabilidades. Os hashes vinculam CIR,
argumentos, estado inicial e resultados.

O limite é de 64 KiB por fonte, 16 passos somados e 4.096 intercalações.
A entrada acima desses limites é recusada integralmente. O modelo não
simula memória fraca, progresso, justiça ou duração das instruções.
O compilador de fonte especializada é compartilhado. A avaliação dos
efeitos é independente do código de máquina. Referências únicas do CIR
estruturado continuam exclusivas.

## Reprodução na raiz

```sh
python -m unittest ailig.tests.test_shared_memory_0_4
python -m unittest docs.fixtures.test_ailig_m5_shared
```

O segundo comando requer Linux x86-64, GNU as, cc e pthreads. Cada tarefa
grava 1 em sua célula e lê a outra. Com ambas inicialmente zeradas, as
seis intercalações produzem (0,1), (1,0) ou (1,1). Duas leituras de zero
exigiriam que cada escrita precedesse a outra e simultaneamente a seguisse.
A fixture exige que cada observação pertença ao conjunto permitido.
Um escalonador real pode produzir só parte desse conjunto.
