# 2B · Contexto para reparos locais

Com o alvo informado, o seletor economizou 16.962 tokens de entrada (19,93%) em 100 solicitações. Escolheu o recorte em 43 casos e manteve a fonte completa nos 57 empates. A política compara apenas os tamanhos das duas entradas de fonte.

| Contexto | Tokens de entrada |
|---|---:|
| Fonte completa | 85.122 |
| Fonte recortada | 68.160 |
| CIR ligado | 1.022.742 |
| Projeção de uma operação | 72.272 |

O [registro por caso](tokens.json) usa o200k_base sobre o JSON canônico enviado como texto, com instrução, alvo, vínculo de versão e exemplo de falha comuns. Os 1.080 tokens das respostas de referência foram contados à parte. A projeção e o recorte contêm informações diferentes. O recorte inclui as funções completas dos alvos e as funções chamadas transitivamente, sem duplicações. Ele pode omitir código necessário para entender o defeito e serve apenas para leitura.

Foram reproduzidas 25 mutações por programa em expr, rle, store e vm. O ensaio reaplica a resposta conhecida no arquivo completo com autorização externa, verifica o recibo, compara o estado restaurado e reexecuta o exemplo. A restauração independe da capacidade de inferir a resposta a partir do contexto.

Nesta medição local não houve inferência, faturamento, localização automática do defeito ou medição de tentativas. Antes de adotar um padrão, medir tarefas inéditas entre módulos, incluindo recuperação de contexto, mensagens de sistema, ferramentas e novas tentativas por solução correta.

## Reprodução na raiz do projeto

Com as dependências Python de desenvolvimento e Node 24, execute

```sh
npm ci --prefix tools/novel --ignore-scripts --no-audit --no-fund
python -m unittest tools.context2b.test_selection
python -m tools.context2b.measure
python -m tools.context2b.prompt expr 0
```

O último comando imprime somente a solicitação selecionada. Os índices começam em zero.

## 2C · Dois operadores omitidos com nomes neutros

O recorte anterior podia incluir uma assinatura sem a decisão que encaminhava a execução ao bloco. A função completa preserva todos os caminhos internos. A seleção de vários alvos reúne suas funções uma única vez, em ordem de fonte. A autorização de edição continua individual.

| Contexto | Acertos | Entrada + saída | Raciocínio incluído na saída |
|---|---:|---:|---:|
| Fonte completa | 12/12 | 181.924 | 96 |
| Blocos | 9/12 | 178.028 | 1.520 |
| Funções | 12/12 | 177.172 | 152 |

O [registro das execuções](neutral.csv) compara 12 novas chamadas do Codex CLI com 24 controles anteriores. Cada contexto usou três repetições dos mesmos quatro programas, três exemplos e dois alvos conhecidos. A validação aplicou os operadores à fonte completa e verificou 13 casos reservados e 32 gerados por programa. Os totais incluem cache e instruções do ambiente. A diferença de 2,61% frente à fonte completa é descritiva. As rodadas ocorreram em momentos diferentes e a versão exata do modelo não foi registrada.

O piloto local anterior por bloco economizava 26,70%. O novo vínculo de contexto altera também a tokenização do identificador em cada entrada. O resultado local de 19,93% mede somente as solicitações serializadas.
