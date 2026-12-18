# AILIG · 30 desafios inéditos

Em 18/12/2026, o Codex resolveu os [30 enunciados](prompts.jsonl) nesta mesma sessão de desenvolvimento. Foram **28 acertos na primeira tentativa**. Dos 28, três foram abstenções exigidas por exemplos ambíguos. Os dois programas rejeitados compilaram e passaram depois de uma correção cada.

| Categoria | Primeira tentativa | Após a correção |
|---|---:|---:|
| Escrever módulos puros a partir do enunciado | 4 de 6 | 6 de 6 |
| Prever o resultado de uma bifurcação e sua junção | 6 de 6 | Sem nova tentativa |
| Prever o último byte de 8 a 64 operações encadeadas | 6 de 6 | Sem nova tentativa |
| Reparar uma operação com solução única | 9 de 9 | Sem nova tentativa |
| Recusar a escolha entre operações indistinguíveis pelos exemplos | 3 de 3 | Sem nova tentativa |

O ensaio é exploratório. A mesma sessão preparou os geradores, conhecia a linguagem e os critérios, escreveu as respostas e conduziu a avaliação. Os desafios compartilham estruturas. Eles não são amostras independentes, e 28 de 30 não estima a taxa de acerto em outros projetos ou modelos. O [piloto anterior](../benchmarks/README.md) e suas 300 solicitações são um conjunto separado.

## Ordem e evidências

1. O [primeiro commit](https://github.com/RagnorEsper/AILIG/commit/fa664a5ff819a22aee12fe58d049fdaf6d336fc8) fixou o [gerador](../../tools/novel/tasks.py), os [vetores e oráculos](../../tools/novel/vectors.py) e os [hashes dos enunciados e da semente](commitment.json). Os seis problemas de geração têm enunciados fixos. A semente determina seus casos de teste e os demais desafios.
2. O [segundo commit](https://github.com/RagnorEsper/AILIG/commit/cabd9c616319320df1d40373498153186a837040) registrou as [30 respostas originais](first/) antes da avaliação. As previsões foram respondidas sem executar os programas ou calcular os resultados por script.
3. A [semente](seed.txt) permite regenerar o conjunto. A [avaliação](evaluation.json) preserva as respostas iniciais e registra as [correções](retry/) separadamente. A ordem dos commits é auditável. A semente ficou no ambiente de trabalho durante o ensaio, sem custódia independente.

## Programas e falhas

| Problema | Casos executados em cada implementação | Resultado |
|---|---:|---|
| G1 · Mediana de três inteiros | 576 | Aprovado após correção |
| G2 · Média com desempate para o par | 128 | Aprovado de primeira |
| G3 · Substituição de faixa de bits com recorte | 307 | Aprovado de primeira |
| G4 · Soma saturada por byte | 177 | Aprovado de primeira |
| G5 · Decodificação estrita de um escalar UTF-8 | 584 | Aprovado de primeira |
| G6 · Menor custo em grade 4 × 4 com obstáculos e saturação | 149 | Aprovado após correção |

Nos programas G1 e G6, as duas saídas de uma instrução `branch` indicavam o mesmo bloco com argumentos diferentes. Os dois compiladores rejeitaram essa construção. As correções criaram destinos distintos e mantiveram o contrato da linguagem.

O avaliador confere a igualdade dos builds e dos artefatos gerados por Python e Rust. Compara os resultados completos e seus recibos nos dois executores. Os programas G1–G6 usam oráculos independentes, incluindo a decodificação UTF-8 estrita do Python e a enumeração de todos os caminhos monotônicos na grade. Nas previsões, o valor de referência vem dos dois executores. Cada reparo único é aplicado ao nó autorizado e passa pelos três exemplos e 48 verificações adicionais. Os totais incluem possíveis entradas repetidas.

A primeira rodada executou 1.667 verificações por implementação. As correções acrescentaram 725. As três abstenções foram avaliadas enumerando as nove operações permitidas. A auditoria da CI repete a correção das respostas arquivadas, sem nova inferência.

## Estresse dos executores

O [teste gerado](../../tools/novel/stress.py) expande a recorrência `x = 5x + 3` módulo 2⁶⁴. A verificação calcula o valor esperado pela fórmula fechada. Os dois executores produziram os valores corretos com limites exatos de 130, 1.026, 4.098 e 8.194 operações. Em cada tamanho, reduzir o limite em uma unidade causou `operation_budget_exceeded` sem recibo de sucesso. O maior artefato tinha 4.313.912 bytes. Os [oito controles por executor](stress.json) ficam fora da pontuação do modelo. Esse teste não determina o limite máximo da linguagem.

## Contagem local

O [relatório](tokens.json) usa `o200k_base` com `tiktoken@1.0.22`. Foram contados **16.015 tokens** nos enunciados em JSON canônico, **2.853** nos arquivos de resposta inicial e **854** nas correções. As respostas incluem as quebras de linha finais. A contagem exclui histórico, ferramentas, instruções de sistema e raciocínio interno. Não há telemetria de inferência nem estimativa de cobrança.

A comparação de tamanho abaixo renderiza os mesmos 12 problemas de reparo em cada formato e mantém os exemplos. Estes totais não se somam aos 16.015. Na avaliação real, cada formato apareceu em quatro problemas distintos.

| Formato | Tokens locais nos 12 enunciados |
|---|---:|
| Código-fonte | 2.268 |
| Grafo CIR ligado | 15.293 |
| Projeção de um nó | 8.032 |

A projeção ocupou 47,5% menos tokens que o CIR completo. A fonte foi a menor representação nestes módulos de uma operação. O resultado descreve estes enunciados curtos e não permite concluir qual representação melhora a precisão do modelo em programas maiores.

## Reprodução

Na raiz da revisão do ensaio, use Linux x86-64 com histórico Git completo, Python 3.12, Rust 1.99.0 e Node 24. A instalação de dependências requer acesso aos registros de pacotes. Os controles seguintes não fazem chamadas a provedores de IA.

```sh
python -m pip install -r ailig/requirements-dev.txt
npm ci --prefix tools/novel --ignore-scripts --no-audit --no-fund
cargo build --locked --release --manifest-path ailig/validator-rs/Cargo.toml --bin ailig
python -m unittest tools.novel.test_novel
python -m tools.novel.tokens --check
python -m tools.novel.evaluate --check
python -m tools.novel.stress --check
```
