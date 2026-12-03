# Patches locais tipados para IA — experimento 0.4

A IA pode receber uma operação selecionada e propor uma alteração pequena.
O validador mantém a versão observada, exige escopo explícito e recompila o
programa inteiro. A aplicação aqui retorna artefatos em memória; a gravação de
um projeto é uma ação separada do aplicativo que integrar esta API.

```python
from pathlib import Path
from ailig import ai_typed_patch_0_4 as graph

source = Path('ailig/examples/soft_float_structured.ailig').read_text(encoding='utf-8')
snapshot = graph.build_snapshot(source)
node = next(n for n in snapshot['nodes'] if n['operation'] == 'doubled')
context = graph.select(snapshot, [node['node_id']])
patch = graph.build_patch(snapshot, {
    node['node_id']: 'let doubled:f32 = float.soft.f32.neg value'
})
result = graph.apply(snapshot, patch, [node['node_id']])
updated_source = graph.project(result['snapshot'])
```

Esse exemplo troca o dobro pelo negativo do valor. O teste executa o programa
alterado em Python e Rust e compara o recibo inteiro. Aceitar tipos e referências
não prova que essa mudança é desejada: testes de comportamento pertencem ao projeto.

O binário `ailig-graph`, gerado com `cargo build --bins --locked` em
`ailig/validator-rs`, recebe um objeto JSON pelo stdin e devolve JSON pelo stdout.
O campo `command` aceita:

| Comando | Campos adicionais |
| --- | --- |
| `snapshot` | `source`, `source_name` |
| `project` | `snapshot` |
| `select` | `snapshot`, `node_ids` |
| `patch` | `snapshot`, `replacements` (mapa ID → declaração let) |
| `apply` | `snapshot`, `patch`, `allowed_node_ids` |
| `repair` | `snapshot`, `candidates`, `allowed_node_ids` |

O stdin tem limite de 4 MiB. Falhas usam stderr e código de saída diferente de
zero. Python e Rust preservam os mesmos bytes canônicos dos artefatos válidos.
O reparo tenta até oito patches fornecidos pelo chamador; ele não chama um modelo.

`python -m ailig.ai_patch_benchmark_0_4` reproduz a medição de bytes. No programa
de 200 operações, a fonte ocupa 9699 bytes, o contexto de uma operação 934 e o
patch 444. O snapshot completo ocupa 150930 bytes: a economia vem da seleção,
e não de enviar o snapshot inteiro ao modelo. Não foi medida economia de tokens
com um tokenizer específico nem taxa de reparo de uma IA.

O contrato completo está em `ailig/spec/AI_TYPED_PATCH_0_4.md`. Esta versão altera
operações existentes: criação, remoção, movimentação e renomeação de nós, mudanças
de interface/CFG e armazenamento durável concorrente ainda precisam de contratos
e evidências próprios. O gap geral `ai-graph-patch` continua aberto.
