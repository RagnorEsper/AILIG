# 0047 · Limites da edição de uma operação

Uma alteração textual pode acrescentar um bloco sem mudar a lista de operações
observadas. Por isso o [protocolo de edição](../spec/AI_TYPED_PATCH_0_4.md)
verifica os limites de linha e compara a estrutura compilada antes e depois.
Python e Rust preservam assinaturas, blocos, terminadores, efeitos e destinos
de chamadas. A operação selecionada pode mudar sua expressão dentro desses
limites. A edição continua em memória e não concede autoridade de execução.

As [regressões](../tests/test_review_contracts_0_4.py) cobrem a divergência entre
separadores, a mudança de alvo e a troca de seletor. O M8 exige um contrato
distinto para mudanças de grafo e avaliação comportamental independente.
