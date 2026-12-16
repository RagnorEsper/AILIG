# 0037 — Seleção de referências emprestadas durante a execução

Esta decisão substitui a exigência de origem única da [ADR 0036](0036-borrowed-returns.md)
para funções internas da ABI de pilha Linux x86-64. Cada saída pode devolver
uma referência única a u64 obtida de qualquer parâmetro emprestado compatível.
As condições podem escolher o endereço em saídas distintas ou antes de uma
junção. A entrada pública conserva a assinatura escalar.

O endereço efetivo segue em RAX e o chamador o guarda em uma posição privada
da pilha. Cada aresta copia o endereço para a posição do parâmetro de destino.
A análise propaga a união das origens possíveis pelas junções e pelos retornos.
Em chamadas aninhadas, cada índice formal é substituído pelas origens do
argumento correspondente. O [exemplo](../examples/m5_select_borrow.ailig)
permuta os argumentos em uma função intermediária, seleciona uma referência
e executa uma soma atômica pelo endereço devolvido.

## Limites e verificação

- O retorno falha se qualquer origem for local à função ou tiver expirado.
- Liberar uma célula invalida todas as vistas que possam apontar para ela.
- Uma chamada ou aresta que possa repetir a mesma origem em dois argumentos
  únicos é rejeitada. A análise conservadora pode recusar combinações seguras
  que dependam de correlações entre ramos.
- Propriedade, tipo e identidade de alocações locais continuam sujeitos às
  regras de junção anteriores. Uma vista nunca concede autorização de liberação.
- A regra não altera as tarefas compartilhadas especializadas nem habilita
  referências a agregados ou transferência de posse.

Os testes comparam Python, Rust e ELF nos dois caminhos. A execução nativa
verifica as duas células e a vista selecionada. Casos inválidos devem preservar
o objeto anteriormente publicado. O pacote Linux recompila e executa o exemplo.
