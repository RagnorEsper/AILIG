# Etapa 1A · Custo do executor estruturado em Linux

No banco com 128 palavras, o recibo e a finalização do resultado ocuparam juntos 52,3% do tempo do processo instrumentado (mediana das frações por execução). O [experimento](../../tools/profile1a/no-clone.patch) elimina uma cópia profunda ao calcular o hash do resultado. A referência `315ee5f` permanece intacta.

## Resultados com 128 palavras

| Tarefa | Recibo e finalização | Redução de tempo na rodada 1 | Rodada 2 |
|---|---:|---:|---:|
| Banco | 52,3% | 9,9% | 6,9% |
| Interpretador de expressões | 40,5% | −0,2% | 8,0% |
| Compressor | 45,2% | 7,0% | 1,8% |
| Máquina virtual | 47,5% | 5,7% | 7,9% |

No banco, as medianas foram 47,34 ms para executar as instruções sem a construção dos rastros, 23,46 ms para os rastros, 57,10 ms para o recibo e 66,61 ms para finalizar o resultado. As três validações levaram 11,85, 6,22 e 6,06 ms. A finalização inclui hash e descarte de estruturas intermediárias. A cópia representa apenas parte desse custo.

O tempo total mediano foi 262,72 ms na referência e 243,94 ms com instrumentação. Essa diferença mostra a incerteza da comparação. As medianas individuais não são aditivas. O tempo fora das fases inclui inicialização, verificações de arquivos e encerramento.

## Método e limites

O [perfil](phases-linux.json) contém sete pares por combinação de tarefa e tamanho (1, 16 e 128 palavras). As [primeira](clone-1.json) e [segunda](clone-2.json) rodadas comparam binários sem instrumentação em oito pares por combinação. Após aquecimento, cada chamada inicia um processo novo e a ordem alterna entre pares. O piloto verifica os 288 resultados. A comparação exige saída idêntica byte a byte nos 72 casos da AILIG.

Cada redução é a mediana de 100 × (1 − candidato / referência) por par. No banco maior, o candidato venceu em sete dos oito pares de cada rodada. A redução variou de −0,6% a 26,7% e de −21,4% a 31,5%. A redução mediana do pico de RSS foi 0,9% e 1,0%. A dispersão recomenda repetir em outro ambiente antes de incorporar a alteração. Faltam medições no mesmo processo e em modo nativo onde houver suporte. Estes dados não medem tokens.

## Reprodução

Use o ambiente Linux do [piloto](README.md) com histórico Git completo. Execute da raiz e preserve os arquivos de cada rodada.

```sh
python -m unittest tools.profile1a.test_profile
python -m tools.profile1a.verify
python -m tools.profile1a.run /tmp/profile.json
python -m tools.profile1a.run --candidate --repeats 8 /tmp/round1.json
python -m tools.profile1a.run --candidate --repeats 8 /tmp/round2.json
```

A [CI](../../.github/workflows/ailig-profile-phases.yml) confere os registros e recompila a variante para repetir os desafios e controles de estresse. Os tempos dependem da máquina.

## Reutilização do processo

O [segundo ensaio](reuse-linux.json) compara o mesmo binário experimental com uma ou seis chamadas completas por processo. Cada chamada relê o artefato, valida as entradas, executa e emite o resultado. A variante mantém a cópia original do resultado. O comando continua recebendo a mesma entrada em todas as repetições. Não há cache explícito nem simulação de requisições concorrentes.

O teste compara toda a saída com a concatenação das respostas da referência nos 72 casos, inclusive durante o aquecimento. A medição usa oito pares em ordem alternada por tarefa e tamanho. A redução por chamada é 100 × (1 − tempo de seis chamadas / (6 × tempo de uma chamada)). Valores negativos indicam aumento. O pico de memória corresponde ao processo inteiro.

Para repetir, execute `python -m tools.profile1a.reuse --output /tmp/reuse.json`. Sem argumentos, o comando verifica os dados arquivados e mostra mínimo, mediana e máximo de cada série.

| Tarefa | Mediana 1 palavra | 16 palavras | 128 palavras | Intervalo em 128 | Redução mediana de CPU em 128 | Maior RSS em 128, uma / seis chamadas (KiB) |
|---|---:|---:|---:|---:|---:|---:|
| Banco | 24,6% | 14,3% | 13,9% | 0,4% a 36,5% | 13,9% | 69.708 / 70.072 |
| Expressões | 17,7% | 12,9% | 8,5% | −9,2% a 17,3% | 8,2% | 32.028 / 31.916 |
| Compressor | 23,2% | 16,1% | 35,8% | 4,2% a 70,6% | 34,4% | 41.016 / 41.052 |
| Máquina virtual | 27,0% | 7,7% | 13,1% | 6,3% a 37,3% | 11,5% | 50.364 / 50.552 |

As 12 medianas foram positivas. A dispersão e a repetição de entradas idênticas limitam a generalização. O ensaio inclui efeitos do alocador e de caches do sistema. O banco teve pico de memória ligeiramente maior com seis chamadas. Não se deve somar esses ganhos aos do experimento anterior.

## Backend nativo Linux x86-64

O [ensaio nativo](native-linux.json) reproduziu os 72 valores esperados do piloto. O emissor exige fonte 0.4 e perfil freestanding. O teste altera apenas esses dois cabeçalhos dos núcleos escalares. O programa C que inicia o processo reaproveita o laço do piloto para passar as palavras e calcular o checksum dos lotes. AILIG executa cada operação sobre uma palavra. A passagem de arrays pela ABI nativa permanece fora deste teste.

Expressões, compressor e máquina virtual compilaram com o emissor de referência. Para o banco, o teste confirma primeiro a rejeição de `u64.to-u32.checked`. Em seguida aplica uma [alteração experimental](../../tools/profile1a/narrow.patch) em cópia temporária. O código compara o valor original com a extensão por zeros dos 32 bits inferiores. Zero e 2³² − 1 passaram. Os valores 2³² e 2⁶⁴ − 1 dispararam a interrupção esperada (SIGILL em Linux).

| Mediana por processo em ms | 1 palavra | 16 palavras | 128 palavras |
|---|---:|---:|---:|
| Expressões | 0,715 | 0,592 | 0,703 |
| Compressor | 0,624 | 0,690 | 0,733 |
| Máquina virtual | 0,622 | 0,664 | 0,658 |
| Banco experimental | 0,664 | 0,612 | 0,710 |

Após aquecimento foram feitas nove medições por combinação. Os tempos incluem inicialização, leitura de argumentos e saída. A compilação ocorre antes da medição. A saída contém apenas o valor final. A ausência de validação do artefato por chamada, rastros e recibos impede atribuir a diferença de tempo frente ao executor estruturado apenas à geração de código. O teste não demonstra equivalência de diagnósticos nem economia de tokens.

Para reproduzir com GNU as e cc, execute `python -m tools.profile1a.native --output /tmp/native.json`. A CI repete as verificações funcionais sem impor limites de tempo de desempenho.

## Lotes nativos em AILIG

O [ensaio de arrays](../../tools/profile1a/arrays.py) aplica a conversão verificada e o [suporte experimental a arrays](../../tools/profile1a/arrays.patch) em uma cópia temporária da referência. AILIG lê os elementos, encadeia o estado e calcula o checksum. O chamador C prepara a memória e imprime a resposta. Execute `python -m tools.profile1a.arrays` em Linux x86-64.

A convenção experimental recebe em RDI um ponteiro de leitura para palavras u64 contíguas, em RSI o estado inicial e em RDX a quantidade de palavras. O resultado volta em RAX. A função exige ponteiro não nulo e o comprimento exato declarado, entre 1 e 128. Cabe ao chamador garantir memória legível e válida durante a chamada. A verificação do comprimento não prova que o buffer tem capacidade suficiente. O acesso usa índices constantes validados. A emissão exige traps terminais e um módulo independente.

- Quatro tarefas × três comprimentos × 16 rotações do corpus produziram 192 respostas iguais às do oráculo Python. O estado inicial foi zero em todos os lotes.
- As 36 chamadas com ponteiro nulo ou comprimento divergente terminaram com SIGILL. O emissor rejeitou comprimento 129 e as quatro entradas de array sem traps.
- A conversão passou por 128 entradas pseudoaleatórias com semente fixa, além dos quatro limites do ensaio escalar. A emissão sem traps foi rejeitada.

Estes testes verificam comportamento. As medições da seção anterior continuam específicas ao laço em C. A ABI experimental ainda precisa de revisão e de medição pareada antes de ser incorporada ao backend de referência.

## Comparação pareada e revisão da ABI

**Decisão da etapa 1A.** Manter os arrays em avaliação. Nenhuma combinação apresentou redução mediana do tempo nas duas rodadas. Em 128 palavras, os objetos dos lotes ocuparam de 13.176 a 13.888 bytes, contra 1.552 a 1.888 bytes dos núcleos escalares. A expansão do código merece investigação antes de integrar esta implementação.

O [comparador](../../tools/profile1a/pairs.c) liga os dois objetos no mesmo executável. Compara o laço C que chama o núcleo escalar com o lote completo em AILIG. Cada amostra processa 32.768 palavras, repetindo uma entrada fixa. Cada par alterna a ordem em relação ao anterior. O tempo inclui a conferência de cada resposta com o oráculo Python. Ficam fora a compilação, o início do processo e a preparação dos dados. O estado inicial é 2⁶⁴ − 18, exceto no compressor, que exige zero.

Cada célula mostra as medianas de 12 pares na [rodada 1](pairs-1.json) e 12 na [rodada 2](pairs-2.json), em porcentagem. O cálculo por par é 100 × (1 − tempo do lote AILIG / tempo do laço C). Valores negativos indicam aumento de tempo.

| Tarefa | 1 palavra | 16 palavras | 128 palavras |
|---|---:|---:|---:|
| Expressões | −7,7 / −11,7 | −10,1 / −3,7 | −4,3 / −12,6 |
| Compressor | −11,5 / −10,2 | −4,6 / −4,2 | −6,5 / −12,3 |
| Banco | −4,6 / −1,5 | +6,0 / −2,8 | −1,9 / +0,2 |
| Máquina virtual | −5,0 / −0,3 | −0,3 / −1,7 | −4,0 / −5,6 |

A revisão separou o símbolo escalar do símbolo experimental `ailig_array_v1_N`, onde N é o comprimento. O emissor escalar rejeita o prefixo reservado e a entrada de array exige o comprimento correspondente. A entrada rejeita também endereços desalinhados a oito bytes. Os controles passaram de 36 para 48 chamadas inválidas. Antes de medir, o comparador posiciona os dados em cada extremidade de uma página somente leitura entre páginas inacessíveis, para detectar acessos indevidos nesses casos.

A [ABI M3](../fixtures/ailig_m3_target_abi_0_1.json) prevê uma cópia alinhada e somente leitura para agregados. A convenção experimental recebe um ponteiro e um comprimento extra. O chamador continua responsável pela cópia e validade do buffer. Um símbolo distinto evita confusão com a entrada escalar padrão, mas ainda falta formalizar essa extensão no contrato e no recibo de emissão. A referência permanece congelada.

Execute `python -m tools.profile1a.pairs --output /tmp/pairs.json`. A CI repete os cálculos e audita as séries arquivadas sem impor metas de velocidade.
