# Boa formacao de dataflow AILIG 0.1

## Modelo

Um modulo possui um mapa finito de operacoes identificadas por `op_id`. Cada output
define no maximo um valor `(op_id, name, type)`. Um input consome um literal ou um
output existente por `from`; nunca ambos e nunca nenhum.

## Regras normativas

Para todo modulo aceito:

1. IDs de operacao e capacidade sao unicos.
2. Nomes de inputs e outputs sao unicos dentro da operacao.
3. Input possui exatamente uma origem: `value xor from`.
4. `from = source` exige que `source` exista e produza output com mesmo `name` e
   `type` do input.
5. Somente `const.int` inicializa output com `value`; outputs calculados nao possuem
   `value` nem `from`.
6. Literal `i32` pertence a `[-2^31, 2^31-1]`; literal `i64` pertence a
   `[-2^63, 2^63-1]`. Booleano nao e inteiro.
7. O grafo dirigido `operacao -> dependencias from` deve ser aciclico. Repeticao
   futura exigira operacao de controle explicita, nao ciclo acidental no dataflow.
8. `arith.add` recebe dois valores do mesmo tipo do output. Overflow da operacao
   continua sendo erro de execucao, mesmo quando cada literal individual e valido.
9. Todo entrypoint referencia operacao existente. O interpretador puro exige que o
   entrypoint selecionado seja `result.return`.

## Algoritmos de referencia

- Resolucao de tipos: lookup por `(source_id, input.name)` e igualdade exata.
- Ciclos: DFS de tres cores (`unseen`, `visiting`, `done`). Aresta para `visiting`
  rejeita o modulo.
- Inteiros: conversao exata para largura declarada, sem coercao de booleano ou float.

Python e Rust implementam essas regras separadamente e devem concordar no corpus e
nas campanhas diferenciais antes de qualquer mudanca semantica ser aceita.
