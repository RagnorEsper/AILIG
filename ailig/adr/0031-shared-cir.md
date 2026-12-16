# 0031 — Especialização de funções do CIR de memória para tarefas atômicas

A ferramenta Python recebe [fonte de memória](../examples/m5_shared_cir.ailig)
e [associações de células](../examples/m5_shared_bindings.json). Execute na raiz
do repositório ou no pacote Linux instalado.

```sh
python -m ailig.shared_cir_0_4 ailig/examples/m5_shared_cir.ailig ailig/examples/m5_shared_bindings.json
```

No pacote, use o diretório `examples/` para ambos os arquivos.
A API `specialize(module, bindings)` aceita o CIR validado pelos compiladores
Python e Rust. O contrato `ailig.shared-bindings/0.1` informa os valores
iniciais de uma ou duas células, duas funções exportadas (podem coincidir),
a ordem das células por tarefa e um argumento u64 por tarefa.

A especialização ocorre antes da execução. Parâmetros de referência única a
u64 representam posições formais. O compilador substitui essas posições por
identidades de células da ABI atômica. Nenhuma referência única é copiada para
outra tarefa. O contrato do interpretador sequencial permanece inalterado.

Cada chamada direta com empréstimo recebe posições distintas e um escalar.
A associação segue a ordem dos argumentos, inclusive em saltos que renomeiam
parâmetros. A expansão aceita até 16 níveis e 64 blocos por função. Rejeita
ciclos, desvios dependentes de leituras concorrentes, estados estáticos, transferência de posse,
operações comuns de memória, duplicação de referências e origens desconhecidas.
O resultado deve vir de uma operação atômica. Aplicam-se os limites da
[ADR 0030](0030-shared-x86-tso.md) sobre o plano expandido.

O recibo vincula o hash do módulo, as associações e a exploração TSO.
Os testes comparam o CIR Python e Rust, a projeção para sequências e os
resultados das funções compiladas em x86-64. A expansão é feita em Python.
A [ADR 0032](0032-shared-branches.md) amplia este contrato com desvios estáticos e junções.
