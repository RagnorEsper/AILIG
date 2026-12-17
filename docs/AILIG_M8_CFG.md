# M8 · Transações de terminadores 0.5

O módulo Python [graph_transaction_0_5](../ailig/graph_transaction_0_5.py)
recebe de um a 16 snapshots AILIG-G 0.3 puros com nomes de módulo distintos.
A função `propose(snapshots, replacements)` associa de uma a 64 chaves
`(módulo, função, bloco)` a linhas completas de branch, jump ou return.
O identificador do terminador é o local no bloco, mesmo se o tipo de desvio mudar.
Cada linha tem até 8192 bytes. O hash da base inclui todos os snapshots,
independentemente da ordem de entrada.

O chamador fornece um conjunto de locais autorizados a
`apply(snapshots, patch, allowed)`. A API confere o hash, a base e a ordem
canônica das edições. Recompila as fontes modificadas e mantém as operações.
Cada módulo editado deve mudar sua representação compilada. A função devolve
todos os snapshots em ordem de módulo e um recibo ligado às duas revisões.
Uma falha invalida a transação inteira. O chamador deve conservar as entradas
imutáveis durante a chamada.

Os [testes](../ailig/tests/test_graph_transaction_0_5.py) comparam a saída
com o compilador Rust. Os módulos são independentes. A coordenação em memória
não grava arquivos, não executa o programa e não concede permissão de implantação.
Persistência concorrente, dependências entre módulos e validação comportamental
permanecem separadas.
