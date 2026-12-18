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

A [correção experimental](../../tools/modules/imports.patch) verifica se cada destino das chamadas diretas e indiretas da raiz pertence ao próprio módulo ou às importações validadas. O teste exige a rejeição dos três projetos com o diagnóstico correspondente e preserva as identidades dos projetos válidos. A correção ainda não está incorporada à distribuição.

A [CI](../../.github/workflows/ailig-locked-modules.yml) contém os comandos de reprodução em cópia descartável da referência. Execute a partir de um clone completo. A escala atual cobre dependências diretas. Permanecem em aberto a composição transitiva, projetos maiores e a avaliação independente com modelos.
