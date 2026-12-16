# 0034 — Desvios dinâmicos aninhados em x86-64

Esta extensão preserva o contrato da [ADR 0033](0033-dynamic-shared.md).
O backend aceita sequências de decisões, inclusive dentro de chamadas
sucessivas. Cada tarefa deve conter uma decisão dinâmica. Cada comparação
continua limitada a uma origem atômica e os dois conjuntos de caminhos
admitem até 256 pares. O limite de operações e o de intercalações são
verificados para cada par antes de gerar o objeto.

O compilador reúne os caminhos pelo prefixo comum de instruções. Cada nó
exige decisões complementares sobre a mesma comparação. A emissão recusa
prefixos divergentes, alternativas ausentes e folhas ambíguas. Cada caminho
executa uma única vez as operações anteriores ao desvio.

O [exemplo](../examples/m5_shared_nested.ailig) usa uma segunda leitura para
selecionar o ramo externo e a primeira leitura no ramo interno. Quando uma
observação anterior é necessária, o backend guarda RAX em uma posição da pilha
e recupera o valor em RCX sem reler a célula compartilhada. O espaço privado
é arredondado para múltiplos de 16 bytes, limitado a 128 bytes pelas 16
operações do plano e liberado na saída comum. O chamador deve fornecer pilha
gravável separada das células. Comparações em ordem direta dispensam esse espaço.

O teste independente enumera as 70 intercalações de quatro operações por
tarefa e compara as multiplicidades com o explorador TSO. Os testes nativos
cobrem valores assimétricos, igualdade, comparação sem sinal e chamadas
sucessivas. O teste do pacote Linux usa o CIR produzido em Rust, compara dois
objetos emitidos pelo backend Python e verifica resultado, célula e restauração
da pilha. A evidência permanece limitada ao alvo Linux x86-64.

A [ADR 0035](0035-paired-observations.md) amplia o limite original para duas observações por comparação.
