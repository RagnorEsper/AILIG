# 2B · Contexto para reparos locais

Com o alvo informado, o seletor economizou 22.723 tokens de entrada (26,70%) em 100 solicitações. Escolheu o recorte em 43 casos e manteve a fonte completa nos 57 empates. A política compara apenas os tamanhos das duas entradas de fonte.

| Contexto | Tokens de entrada |
|---|---:|
| Fonte completa | 85.094 |
| Fonte recortada | 62.371 |
| CIR ligado | 1.022.714 |
| Projeção de uma operação | 72.244 |

O [registro por caso](tokens.json) usa o200k_base sobre o JSON canônico enviado como texto, com instrução, alvo, vínculo de versão e exemplo de falha comuns. Os 1.080 tokens das respostas de referência foram contados à parte. A projeção e o recorte contêm informações diferentes. O recorte inclui o bloco, assinaturas vizinhas e funções chamadas transitivamente. Ele pode omitir código necessário para entender o defeito e serve apenas para leitura.

Foram reproduzidas 25 mutações por programa em expr, rle, store e vm. O ensaio reaplica a resposta conhecida no arquivo completo com autorização externa, verifica o recibo, compara o estado restaurado e reexecuta o exemplo. A restauração independe da capacidade de inferir a resposta a partir do contexto.

Não houve inferência, faturamento, localização automática do defeito ou medição de tentativas. Antes de adotar um padrão, medir tarefas inéditas entre módulos, incluindo recuperação de contexto, mensagens de sistema, ferramentas e novas tentativas por solução correta.

## Reprodução na raiz do projeto

Com as dependências Python de desenvolvimento e Node 24, execute

```sh
npm ci --prefix tools/novel --ignore-scripts --no-audit --no-fund
python -m unittest tools.context2b.test_selection
python -m tools.context2b.measure
python -m tools.context2b.prompt expr 0
```

O último comando imprime somente a solicitação selecionada. Os índices começam em zero.
