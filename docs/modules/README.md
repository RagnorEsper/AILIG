# Etapa 1B · Máquina de duas instruções

A primeira escala reúne 918 linhas de AILIG, 11 módulos e 22 funções. O [programa principal](pipeline.ailig) recebe dois códigos de operação, três argumentos para cada um e um estado inicial. A saída da primeira instrução alimenta a segunda. O programa usa dez pacotes identificados por conteúdo, com dependências diretas. O [reprodutor](../../tools/modules/replay.py) lista os caminhos das fontes existentes e cria o repositório de pacotes em diretório temporário.

| Código | Operação |
|---|---|
| 0 a 3 | Expressão, compressão RLE, banco em memória e máquina virtual do piloto |
| 4 | Unidade aritmética do controle de manutenção |
| 5 a 8 | Mediana, média com arredondamento para par, substituição de bits e decodificação UTF-8 |
| 9 | Pilha de bytes |
| Outros | Devolve o maior u64 |

A [pilha](stack.ailig) usa o marcador 1 acima do último byte ocupado. O byte menos significativo é o topo. As ações de 0 a 4 inserem, removem, duplicam, trocam os dois primeiros itens ou consultam o topo. O retorno 0 indica erro ou uma consulta cujo valor é zero. A API inicial aceita sete bytes. A segunda versão recebe também o limite de inserção, de zero a sete, sem alterar as operações de leitura e remoção.

## Migração e reversão

Os dois compiladores geram os pacotes. O teste compara as compilações vinculadas e os relatórios de execução Python e Rust com 27 casos na versão inicial, 27 após a migração e 27 após restaurar os pacotes originais. A migração altera dois módulos e reduz de 501 para 500 o número de operações no código intermediário. As duas combinações de interfaces incompatíveis devem falhar. A reversão deve recuperar as identidades de compilação, dependências e testes do [relatório](report.json).

## Falha na verificação das importações

Os vinculadores da referência aceitam três projetos incorretos. O primeiro chama diretamente uma função privada. O segundo omite a declaração de importação de uma função pública chamada pelo módulo principal. O terceiro inclui uma função privada na tabela de chamada indireta. A reprodução verifica a aceitação na compilação, sem executar esses projetos.

A correção incorporada aos vinculadores [Python](../../ailig/g_structured_linker_0_3.py) e [Rust](../../ailig/validator-rs/src/g_structured_linker_0_3.rs) verifica se cada destino das chamadas diretas e indiretas da raiz pertence ao próprio módulo ou às importações validadas. O teste exige a rejeição dos três projetos com o diagnóstico correspondente e preserva as identidades dos projetos válidos. O diagnóstico estruturado é `undeclared_call`. A validação cobre inclusive destinos não selecionados de tabelas mistas. Destinos privados dentro do pacote recebem o nome qualificado ao vincular. A distribuição publicada permanece inalterada.

A [CI](../../.github/workflows/ailig-locked-modules.yml) contém os comandos de reprodução em cópia descartável da referência. Execute a partir de um clone completo. A escala atual cobre dependências diretas. Permanecem em aberto a composição transitiva, projetos maiores e a avaliação independente com modelos.

## Escala próxima de 10 mil linhas

O [gerador](../../tools/modules/scale.py) usa a base Unicode 15.0 do CPython 3.12 para localizar as 1.334 transições de aceitação de um único caractere por `str.isidentifier()`. A raiz decodifica entre um e quatro bytes UTF-8 com o módulo AILIG já validado e encaminha o valor para uma de 11 árvores de decisão. Cada comparação divide o conjunto restante de intervalos. O resultado é 1 para um caractere que pode formar sozinho um identificador Python e 0 nos demais casos, inclusive UTF-8 inválido.

O [relatório](scale.json) registra 9.554 linhas geradas e reutilizadas, 13 módulos, 14 funções e 4.079 operações. Os 26 casos verificam os dois lados de cada divisão entre pacotes, o sublinhado, os extremos e três entradas UTF-8 inválidas. O oráculo usa a mesma base de caracteres que orienta a geração. O ensaio mede compilação, vinculação e execução de código gerado. Não mede manutenção manual, cobertura exaustiva de Unicode nem desempenho de inferência.

Execute da raiz com as dependências de desenvolvimento instaladas.

```sh
cargo build --release --locked --manifest-path ailig/validator-rs/Cargo.toml --target-dir ailig/validator-rs/target --bin ailig
python -m tools.modules.replay
python -m tools.modules.scale
```

A opção `--baseline` do primeiro comando Python é exclusiva da reprodução com o vinculador antigo. Para os ensaios históricos que exigem a árvore congelada, use uma cópia separada com `git worktree add --detach ../ailig-historical 730f06a391d56306527dee8b46aecf0f7c77060a`. Isso preserva os controles de identidade dos pilotos anteriores.

## Escala de 50 mil linhas e dependências transitivas

O [gerador](../../tools/modules/unicode50.py) produz uma consulta de propriedades Unicode 15.0. A entrada recebe o campo, o tamanho e os bytes UTF-8 de um caractere em ordem little-endian. Os campos 0 e 1 devolvem índices nas listas de categorias gerais e classes bidirecionais do [relatório](unicode50.json). O campo 2 retorna a classe de combinação e o campo 3 informa se o caractere é numérico. Uma entrada inválida devolve o maior inteiro u64.

São 50.875 linhas de fonte, 22 módulos, 23 funções, 14.487 blocos e 21.768 operações. As comparações nas árvores correspondem a mudanças reais de propriedades. A raiz pede quatro pacotes de índice. Seus metadados de versão exigem 16 tabelas e um decodificador compartilhado. O resolvedor 0.4 fixa uma versão de cada pacote e o vinculador 0.3 recebe a lista completa. A raiz declara explicitamente as funções utilizadas, inclusive as chamadas indiretas às tabelas. A transitividade medida é a da resolução de versões e artefatos.

O [controle de resolução](../../tools/modules/resolution.py) compara os dois resolvedores em oito situações. Cobre o registro inicial, a ordem invertida, uma versão principal incompatível, a volta à versão anterior após conflito, restrições inconciliáveis, ausência de uma tabela, ciclo e duplicação de versão.

A execução compara os projetos vinculados e os 26 resultados entre Python e Rust. A [auditoria dos intervalos](../../tools/modules/intervals.py) percorre as árvores do código intermediário e confere as quatro propriedades dos 1.114.112 pontos de código, inclusive substitutos que o decodificador UTF-8 rejeita. São 4.456.448 verificações estruturais. A geração e a auditoria usam a mesma base Unicode. O ensaio avalia escala, resolução e consistência, sem medir economia de tokens ou manutenção por modelos.

Com o binário de produção compilado como na seção anterior e Python 3.12, o primeiro comando reproduz o ensaio. O segundo exporta as fontes para um diretório novo.

```sh
python -m tools.modules.unicode50
python -m tools.modules.unicode50 --sources /tmp/ailig-unicode50
```
