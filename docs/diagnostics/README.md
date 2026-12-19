# Diagnóstico de destinos repetidos

Na raiz do projeto, execute `python -m tools.diagnostics.branch docs/novel/first/G1.ailig`. O comando termina com código 1 se a construção do snapshot falhar e 0 em caso de sucesso. A ferramenta usa o compilador Python e mantém a mensagem original. Quando a causa é um destino de branch repetido, mostra as linhas, funções, blocos e destinos encontrados na fonte e sugere um bloco intermediário com salto. Não altera o programa nem as regras de validação.

A extensão é opcional e reconhece instruções estruturadas em uma linha. As mensagens nativas permanecem inalteradas. O diagnóstico da primeira função não impede a ferramenta de listar outras ocorrências no arquivo.

## Ensaio de usabilidade

Quatro sessões efêmeras do Codex CLI 0.172.0-alpha.2, esforço médio e sem ferramentas, receberam os programas originais rejeitados, com ordem invertida em G6. O modelo deveria devolver a fonte completa. Havia uma segunda tentativa disponível em caso de rejeição do snapshot. Nenhuma foi necessária. A versão exata do modelo não foi registrada.

| Programa | Tokens com mensagem original | Tokens com orientação | Casos por resposta |
|---|---:|---:|---:|
| G1 | 16.236 | 14.893 | 576 |
| G6 | 15.621 | 15.640 | 149 |
| Total | 31.857 | 30.533 | 725 |

As quatro soluções passaram na primeira tentativa, sem reincidência. As duas orientadas usaram o salto sugerido. O total inclui a entrada em cache e o contexto do ambiente. A variação entre sessões e a amostra pequena impedem atribuir a diferença de tokens à orientação.

A [coleta](trial.json) inclui as respostas e os hashes das solicitações. Após compilar a CLI Rust de release, use `python -m tools.diagnostics.trial` para reproduzir a rejeição inicial e as 1.450 verificações por implementação. A CI também executa `python -m unittest tools.diagnostics.test_branch`.
