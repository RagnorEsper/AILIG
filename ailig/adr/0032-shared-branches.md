# 0032 — Desvios estáticos e junções em tarefas compartilhadas

Esta decisão amplia a [ADR 0031](0031-shared-cir.md). O [exemplo](../examples/m5_shared_branch.ailig)
seleciona a ordem de uma escrita usando o argumento fixado para cada tarefa.

```sh
python -m ailig.shared_cir_0_4 ailig/examples/m5_shared_branch.ailig ailig/examples/m5_shared_bindings.json
```

O especializador resolve comparações locais u64.eq e u64.lt entre argumentos
conhecidos e literais. Uma leitura atômica depende do escalonamento e não pode
determinar um desvio nesta etapa. Cada sequência gerada vale apenas para os
argumentos e associações indicados no recibo. Alterar o argumento exige nova
especialização. O código nativo resultante executa o caminho selecionado.

A primeira travessia segue as condições reais. Em seguida, o validador percorre
as alternativas de cada chamada, inclusive combinações inviáveis, antes de
liberar o plano. Cada parâmetro de referência deve designar a mesma célula em
todos os caminhos que convergem no bloco, dentro do mesmo contexto de chamada.
Chamadas distintas podem permutar suas células. Um ramo inativo com origem
ambígua, alias ou operando obsoleto invalida a tarefa inteira.

Por tarefa, o limite é de 64 caminhos, 64 decisões por caminho e 65536 visitas
somadas a blocos e operações. Os limites de chamadas, operações atômicas e
intercalações da ADR 0031 continuam valendo. A validação interrompe o processo
quando excede o orçamento. O recibo preserva a identidade do módulo original,
mesmo quando caminhos especializados produzem sequências idênticas.

Os testes comparam os módulos Python e Rust e exercitam as duas ordens, suas
combinações e o maior argumento u64 no executável x86-64. Desvios dependentes de
leituras concorrentes e ciclos continuam fora deste modelo.

A [ADR 0033](0033-dynamic-shared.md) introduz um contrato separado para explorar desvios dinâmicos.
