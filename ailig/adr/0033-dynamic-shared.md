# 0033 — Desvios dependentes de observações atômicas

A [fonte de exemplo](../examples/m5_shared_dynamic.ailig) utiliza
[associações dinâmicas](../examples/m5_shared_dynamic.json). O comando abaixo
executa o modelo Python. No pacote Linux instalado, retire o prefixo ailig/
dos dois caminhos de entrada.

```sh
python -m ailig.shared_cir_0_4 ailig/examples/m5_shared_dynamic.ailig ailig/examples/m5_shared_dynamic.json
```

O contrato ailig.shared-dynamic-bindings/0.1 preserva os campos da ADR 0031.
A especialização estática continua rejeitando condições dinâmicas. A API
execute aceita o contrato dinâmico para explorar duas tarefas no modelo
[x86-64 TSO](0030-shared-x86-tso.md). O compilador Rust e o Python produzem
o mesmo CIR no exemplo. A emissão inicial cobre uma comparação dinâmica por tarefa.

## Semântica

Cada comparação u64.eq ou u64.lt pode usar uma origem atômica distinta,
o argumento da tarefa e literais. O valor observado inclui o resultado
anterior de uma atualização atômica. A exploração associa cada decisão à
operação que produziu o valor. O teste ocorre imediatamente após essa operação,
antes de agregar estados equivalentes. A decisão depende apenas desse valor e
de constantes. Uma publicação posterior não altera a observação já realizada.

O validador verifica todos os ramos e aplica as regras de origem da ADR 0032.
Para cada par de caminhos, a exploração ignora transições que contradizem as
decisões exigidas. Os pares são disjuntos pelas decisões tomadas. Caminhos
inviáveis recebem contagem zero. O limite de 256 pares e o orçamento comum de
65536 estados interrompem a análise inteira quando excedidos.

## Evidência

O recibo ailig.shared-dynamic-receipt/0.1 registra hashes do módulo e das
associações, condições por par, multiplicidades e uma sequência de ações
por resultado final. A referência em C11 usa duas threads e compara valores
retornados e células finais. Um segundo teste enumera as 20 intercalações
do exemplo sem usar o explorador e reproduz as sequências do recibo.
Essa contagem vale para o exemplo com escrita SeqCst. Escritas release podem
introduzir ações de publicação adicionais.

## Emissão x86-64

O backend x86_64_scalar_0_1 aceita um objeto JSON canônico com os quatro
campos schema (ailig.shared-dynamic-native/0.1), module (CIR de memória
validado), bindings (associações dinâmicas) e task (índice 0 ou 1). Emitir um
objeto por tarefa com símbolos diferentes e as mesmas associações. O chamador
inicializa as células antes das tarefas e passa seus endereços na ordem da
declaração das células, seguidos do argumento vinculado à tarefa.

Cada decisão exige dois ramos com condições complementares e instruções
idênticas até a origem da comparação. A comparação usa o valor observado em
RAX, sem reler a memória. A sequência rejeita em execução um argumento diferente
do vinculado ou dois endereços iguais. A opção terminal_traps também verifica
ponteiros nulos e alinhamento. A validade da memória é obrigação do chamador.

O teste nativo liga os dois objetos à mesma infraestrutura de threads da
referência C11 e verifica resultados e estados finais em cinco cenários.
A [ADR 0034](0034-nested-shared.md) amplia a emissão para desvios aninhados e sucessivos.

A [ADR 0035](0035-paired-observations.md) estende as comparações a duas origens atômicas independentes.
