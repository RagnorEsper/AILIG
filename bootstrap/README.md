# Reconhecimento incremental de lexemas

## Atualização de 02/01/2027

O plano 192 conduz a vida dos recursos em V6. A entrada de CIR de memória usa oito regiões na classificação. A retomada usa sete. A igualdade canônica precede a emissão. O plano 135 trabalha com deslocamentos na saída pendente. Os planos 265 e 266 ordenam, respectivamente, tipos freestanding e chaves escalares ou nomes de blocos. A referência portátil conserva as operações anteriores. Consulte a [auditoria](../project_memory/AUDITORIA_HOST_2027_01_02.md) para reproduzir o diagnóstico das três importações C.

Os planos usam a mesma ligação estática para buscar instruções e executar regras. Os módulos `module`, `declaration`, `flow` e `value` exportam `rules`. O [registro](../tools/bootstrap/selector_registry.py) resolve as ações locais antes da emissão. O plano manual 23 também usa os novos identificadores. O modo fixo da máquina não recebe alocador. Continuam três importações C no leitor. Consulte a [auditoria e a reprodução](../project_memory/AUDITORIA_HOST_2027_01_02.md) para os limites desta etapa.

## M10 em desenvolvimento — 2026-12-31

O [plano modular 261](native-module-semantics.txt) resolveu o limite
de regiões na análise dos terminadores. Os planos 259, 261 e 258 cobrem
assinaturas, tipagem, quadros e proveniência. O plano 262 resolve os tipos de parâmetros por bloco e o 263 organiza a emissão por função. O host ainda aplica as operações de saída. Permanecem os três imports C e a
validação integral do bootstrap.


[lexeme.ailig](lexeme.ailig) implementa em AILIG-G 0.3 as regras
`IDENTIFIER` e `INTEGER_LITERAL` do [parser](../ailig/g_bounded_parser_0_3.py).
É um componente experimental para o M10. O compilador atual continua em uso.

O chamador delimita um único lexema e começa com estado 0. Passe a
`main(count,state,word)` de um a oito bytes por chamada, primeiro byte nos
oito bits menos significativos. Reutilize o retorno como estado. Pare ao
primeiro erro. Para encerrar, passe contagem zero uma vez.

| Retorno | Significado |
|---|---|
| 1–96 | Identificador válido com esse comprimento |
| 97 | Sinal negativo aguardando dígito |
| 98 | Inteiro decimal válido sintaticamente |
| 99 | Byte incompatível com o lexema |
| 100 | Identificador acima de 96 bytes |
| 101 | Estado ou contagem inválidos |
| 102 | Lexema vazio |
| 103 | Sinal sem dígitos |

O grafo acíclico contém oito passos que compartilham a função de transição.
A representação aceita fragmentos de tamanho variável e ignora os bits fora
da contagem. O reconhecimento de inteiros não converte o valor nem verifica
a faixa do tipo. A separação dos lexemas no fonte ainda cabe ao chamador.

Para verificar, compile o binário de referência e execute os testes na raiz.

```sh
cargo build --release --locked --manifest-path ailig/validator-rs/Cargo.toml --target-dir ailig/validator-rs/target --bin ailig
python -m unittest tools.bootstrap.test_lexeme
```

## Fluxo de bytes do perfil estruturado

A entrada `scan(byte,position,state)` separa lexemas de assinaturas e corpos
de funções. Comece na posição zero com estado 120 para o cabeçalho ou zero para um fragmento. Passe um byte por vez e use
256 para fim do fluxo. A posição é um deslocamento absoluto em bytes de
até 48 bits, fornecido pelo chamador.

O resultado contém posição nos 48 bits superiores, evento nos oito seguintes
e estado nos oito inferiores. O estado 104 guarda um zero isolado. O código
105 rejeita continuação desse zero ou zero após sinal negativo, conforme a
forma decimal canônica do parser estruturado. Os erros 99, 100 e 103
apontam para o byte que revelou a falha, inclusive o fim do fluxo. Argumento
fora do domínio retorna 101 sem posição. Pare em qualquer erro.

| Evento | Ação do chamador |
|---|---|
| 0 | Consuma o byte. Estado zero indica espaço, tabulação, CR ou LF |
| 1 | Emita identificador e reapresente o delimitador com estado zero |
| 2 | Emita inteiro e reapresente o delimitador com estado zero |
| 3 | Emita e consuma pontuação simples de `(),:<=>` |
| 4 | Emita a seta e consuma o segundo byte |
| 5 | Encerre o fluxo |
| 6 | Emita o literal incluindo as aspas e consuma a aspa final |
| 7 | Emita o cabeçalho e reapresente CR, LF ou fim do fluxo com estado zero |

Os estados 120 a 129 reconhecem a linha canônica `ailig 0.3`. O código 108
indica o primeiro byte divergente ou a posição de truncamento. O chamador
deve normalizar espaços externos antes de iniciar se aceitar outras formas.

Os estados 110 a 115 processam texto, escapes JSON simples e quatro dígitos
hexadecimais após um escape Unicode. O erro 106 indica controle bruto ou
fim prematuro. O erro 107 indica escape inválido. Os bytes são preservados.
O módulo de valores valida o conteúdo após o evento 6.


Palavras reservadas e os prefixos `char` e `bytes` são identificadores.
A verificação de tipos e a gramática ficam para o parser.
O chamador de referência está em [test_scan.py](../tools/bootstrap/test_scan.py).
Execute `python -m unittest tools.bootstrap.test_scan` após a compilação.

## Validação de conteúdo

Após o evento 6, use [value.ailig](value.ailig) com os bytes entre as aspas,
sem decodificação prévia. A função `main(byte,capacity,kind,state)` recebe
um byte por vez, começando com estado zero. Repasse o estado devolvido e
mantenha tipo e capacidade constantes. O valor máximo de u64 sinaliza erro.
Pare no primeiro erro. Envie 256 ao final para obter o tamanho decodificado
em bytes. O retorno final não é um novo estado.

| kind | Conteúdo | capacity |
|---|---|---|
| 0 | Texto JSON, UTF-8 válido e escapes Unicode com pares substitutos completos | Limite em bytes UTF-8 após decodificação |
| 1 | Exatamente um escalar Unicode | 4 |
| 2 | Base64URL canônico sem preenchimento e com bits residuais nulos | Máximo de bytes binários |

O estado interno guarda o comprimento nos bits superiores e a fase nos
oito inferiores. Em texto, as fases 1–9 e 20 verificam continuações UTF-8.
As fases 10–19 e 21–29 tratam escapes. Em Base64URL, os dois bits inferiores
indicam a posição no grupo e o bit 2 registra resíduos até o próximo símbolo.
Somente estados produzidos pela mesma execução são válidos.

A implementação verifica o tamanho sem materializar o conteúdo. Para declarações simples, o parser abaixo determina o tipo e a capacidade. O [teste de integração](../tools/bootstrap/test_value.py)
encadeia os dois módulos em Python e Rust. Execute
`python -m unittest tools.bootstrap.test_value` após a compilação release.

## Declarações com literais

[declaration.ailig](declaration.ailig) recebe eventos de uma única declaração
`let nome:tipo = literal`. Aceita `char`, `bytes<N>`, `string<N>`, `bool` e inteiros de 8, 16, 32, 64 ou 128 bits com ou sem sinal.
O parser exige o prefixo correspondente em literais de caractere e bytes.
A capacidade máxima é 1.048.576 bytes. Para `char`, o limite é quatro
bytes e o validador exige exatamente um escalar Unicode.

Passe os eventos a `main(event,state,word)`, começando no estado zero.
Para nomes e pontuação use os bytes em ordem little-endian, com zero para
nomes maiores que oito bytes. Para um inteiro, envie o primeiro byte ASCII
no evento 2 e cada byte restante no evento 8. Assim o parser distingue
dígitos do mesmo número e números separados. Guarde o conteúdo do evento 6
para a validação. Envie o evento 5 ao final. O máximo de u64 indica erro
em qualquer passo. Para os tipos entre aspas, o resultado final é
`16 * capacidade + tipo`, usando os códigos de [value.ailig](value.ailig).

### Booleanos e inteiros

O evento 1 transporta `true` e `false`. O sinal de menos, quando presente,
ocupa o primeiro byte do evento 2. O evento 8 continua o mesmo literal.
O resultado é `16 * largura + código`. O código 3 indica booleano com
largura zero, 4 indica inteiro sem sinal, 5 indica inteiro com sinal e
valor não negativo e 6 indica inteiro com sinal e valor negativo.
A largura inteira é medida em bits. O sinal do valor não altera o tipo.
O resultado descreve a declaração validada, sem materializar a constante.

O parser rejeita zeros à esquerda, sinal positivo explícito, zero negativo
e estouro. Para evitar estouros no próprio analisador, `bound` guarda
os limites de magnitude como grupos de até 16 algarismos, quatro bits por
algarismo, do primeiro no campo menos significativo ao último. O estado
registra a quantidade de algarismos consumidos e a primeira divergência
do limite. A comparação só restringe a magnitude ao atingir a largura
decimal do limite. Uma sequência mais longa é sempre inválida.

O [teste integrado](../tools/bootstrap/test_declaration.py) transporta os
eventos entre os três módulos e confere os resultados em Python e Rust.
O parser opera sobre tokens, sem impor espaçamento canônico ou verificar
o escopo dos nomes. A integração ao compilador de produção continua pendente.

## Assinaturas de funções

A entrada `signature(event,state,word)` de [declaration.ailig](declaration.ailig)
recebe os tokens de uma assinatura `fn` ou `export fn`. Aceita listas vazias
e parâmetros nomeados. Os tipos reconhecidos são os de declarações,
acrescidos de `f32` e `f64` (código 7, largura em bits). O suporte a esses
tipos na assinatura não inclui a leitura de constantes de ponto flutuante.

Comece no estado zero. Use o protocolo de eventos das declarações, com o
evento 4 para a seta. O chamador guarda o nome da função, a visibilidade
e os nomes dos parâmetros. Para o segundo parâmetro em diante, antes de
enviar o nome, forneça eventos 9 com os bytes dos nomes anterior e atual
em ordem, como `256 * anterior + atual`. Complete o nome mais curto com
zeros à direita. A comparação em AILIG exige ordem estritamente crescente
e usa o nome completo. Os quatro bits inferiores do estado são a fase.

- A fase 8 sinaliza um parâmetro completo. Leia o descritor com `state >> 8`.
- A fase 11 indica que o tipo de retorno foi lido. Envie o evento 5 para
  confirmar o fim e obter o descritor de retorno.
- O máximo de u64 sinaliza erro. Cada descritor usa os mesmos quatro bits
  inferiores de tipo das declarações e o restante para largura ou capacidade.

O [teste integrado](../tools/bootstrap/test_signature.py) mostra a sequência.
A entrada consome uma assinatura por vez. Tipos compostos e aliases permanecem fora deste recorte.

## Bloco de entrada, declarações locais e retorno

A entrada `body(event,expected,output,state,word)` de
[declaration.ailig](declaration.ailig) reconhece um único bloco
`block entry(...)` com zero ou mais declarações locais, seguido de
`return nome` e `end`. Os parâmetros do bloco
podem usar nomes diferentes dos declarados na assinatura. A sequência de
tipos deve coincidir, incluindo sinal, largura e capacidade.

Comece com estado zero. Use os eventos de assinatura, inclusive os pares
de bytes para a ordenação dos nomes. Mantenha em `output` o descritor de
retorno da assinatura. O [chamador de referência](../tools/bootstrap/test_body.py)
mantém a lista de parâmetros e a tabela de nomes em Python.

- Em `expected`, forneça o próximo descritor da assinatura ou o máximo de
  u64 quando a lista acabar. Ao atingir a fase 8, registre o nome local
  com o descritor `state >> 8` e avance a lista.
- Na fase 9, aceite outra declaração literal ou um retorno. Ao ler
  `let`, o estado passa a 18. Para o identificador seguinte, consulte a
  tabela de nomes do bloco e forneça em `expected` o descritor existente
  ou o máximo de u64 se o nome estiver livre. A função rejeita a
  redefinição de parâmetros e de valores locais.
- Enquanto a fase for 2, envie os eventos da declaração e termine a linha
  com o evento 10. O descritor fica em `state >> 4` após esse evento.
  Para inteiros com sinal, a magnitude negativa e a positiva recebem o
  mesmo descritor de tipo. Valide o conteúdo entre aspas com
  [value.ailig](value.ailig) antes de inserir o nome na tabela. Uma falha
  invalida a função inteira, mesmo que o retorno não use esse nome.
- Na fase 13, forneça em `expected` o descritor associado ao nome devolvido
  ou o máximo de u64 se o nome não existir. A função em AILIG verifica a
  existência e a compatibilidade com o tipo de retorno.
- O evento 5 após `end` devolve zero para sucesso. Pare ao receber o máximo
  de u64 em qualquer etapa.

Esta entrada opera sobre tokens e usa um delimitador de linha fornecido
pelo chamador para cada declaração. Os desvios são verificados separadamente pelo módulo de fluxo. Chamadas indiretas ainda dependem do compilador de referência.

### Operações aritméticas inteiras

O bloco aceita declarações da forma `let z:u32 = u32.add.checked x y`.
O tipo do resultado, o prefixo da operação e os dois operandos devem
coincidir em largura e sinal. Os nomes podem referenciar parâmetros ou
declarações anteriores. O nome em definição só fica disponível após a
validação completa da linha.

| Operações | Modos aceitos |
|---|---|
| `add`, `sub`, `mul` | `checked`, `wrapping`, `saturating` |
| `div` | `checked` |
| `rem` | Sem sufixo |

Na posição de uma expressão inteira ou booleana, o chamador separa o identificador da
operação nos pontos. Entrega o tipo no evento 11, a operação no 12 e,
quando presente, o modo no 13. Cada parte usa os primeiros oito bytes
em `word`, em ordem little-endian. Apenas o evento 13 aceita mais dois
bytes em `expected`, que vale zero quando não há excedente.

Durante a operação, o bit 40 do estado interno (`state >> 4`) fica ativo.
O chamador entrega cada operando como identificador no evento 1 com seu
descritor em `expected`, ou o máximo de u64 para nome ausente. O evento
10 encerra a declaração e expõe o descritor do resultado. Essa verificação
é estática. Divisão por zero e estouro durante a execução permanecem sob
responsabilidade do executor.

### Comparações e lógica booleana

O parser do bloco de entrada aceita `eq`, `lt`, `le`, `gt` e `ge` com
dois operandos inteiros do tipo indicado pelo prefixo. A largura e o
sinal de ambos devem coincidir. O tipo declarado do resultado é `bool`.

As operações `bool.and` e `bool.or` exigem dois booleanos. A operação
`bool.not` exige um. Nenhuma delas aceita sufixo de modo. Parâmetros,
literais já vinculados a nomes e resultados anteriores podem alimentar
a operação seguinte. Os eventos 11 e 12 transportam o prefixo e o operador,
seguidos dos nomes e do evento 10. A validação permanece estática.

### Operações bit a bit e deslocamentos

Para inteiros de 8 a 128 bits, `and`, `or` e `xor` exigem dois operandos do
tipo indicado pelo prefixo. `not` exige apenas um. Em `shl` e `shr`, o
primeiro operando define o tipo do resultado e o segundo deve ser `u32`,
inclusive quando o primeiro é um inteiro com sinal. O descritor de `u32`
é 516 (32 × 16 + 4). Os operadores usam os eventos 11 e 12 sem sufixo de
modo. A verificação da distância durante a execução cabe ao executor.

### Conversões explícitas entre inteiros

A declaração `let n:u32 = u64.to-u32.checked x` exige um operando
`u64` e produz um valor local `u32`. Os dez tipos inteiros podem aparecer
como origem e destino. O destino deve coincidir com a anotação da declaração.
Os modos permitidos são `checked`, `wrapping` e `saturating`.

O evento 11 fornece o tipo de origem, o evento 12 traz `to-` seguido do
destino e o evento 13 seleciona o modo. O parser guarda os dois descritores
durante a validação. Confere o operando contra a origem e publica o destino
no fim da linha. As demais operações inteiras com resultado inteiro continuam
exigindo que o prefixo corresponda ao tipo declarado. O tratamento de valores
fora da faixa do destino permanece no executor.

### Chamadas diretas

A entrada `body` aceita `let z:u8 = call choose x y`. A assinatura de
`choose` precisa declarar dois parâmetros com os tipos de `x` e `y`,
nessa ordem, e retorno `u8`. Uma função sem parâmetros recebe apenas o
nome após `call`. O resultado fica disponível para declarações posteriores.

O chamador indexa as assinaturas por nome completo antes de validar o corpo.
Na fase 2, consulte `state >> 48` depois de consumir cada evento.

- 1 indica que o próximo identificador é a função. Forneça em `expected`
  o descritor de retorno ou o máximo de u64 para função desconhecida.
- 2 indica que o parser espera argumentos ou o fim da linha. Para cada nome,
  forneça em `word` o tipo do valor local e em `expected` o próximo tipo
  da assinatura. Use o máximo de u64 para um valor desconhecido ou uma
  lista esgotada. O parser rejeita também dois sentinelas iguais.
- No evento 10, envie o próximo tipo esperado ou o máximo de u64 se não
  houver mais parâmetros. Só uma lista esgotada permite publicar o resultado.

O [teste integrado](../tools/bootstrap/test_body.py) usa as assinaturas
produzidas pela entrada `signature`. A tabela permanece em Python. A análise
de ciclos de chamadas e a execução das funções ficam fora deste componente.

### Saltos e desvios condicionais

[flow.ailig](flow.ailig) verifica um terminador por vez. Aceita
`jump destino(argumentos)` e `branch condição then a(argumentos) else b(argumentos)`.
A condição precisa ser um valor booleano disponível no bloco de origem.
Os dois destinos de um desvio condicional precisam ser distintos.

Comece em estado zero. Passe os eventos do scanner a
`main(event,expected,state,word)`. O máximo de u64 indica erro.
O evento 5 devolve zero apenas após o fechamento da última lista.
Use os quatro bits inferiores do estado para escolher os dados da chamada.

- Na fase 1, forneça em `expected` o descritor da condição.
- Nas fases 3, 4 e 5, forneça em `expected` a identidade do bloco alvo.
  Use um inteiro positivo de 32 bits por bloco, sem colisões, ou zero se
  o nome não existir. Reinicie a leitura dos parâmetros para cada destino.
- Nas fases 7 a 9, forneça em `expected` o descritor do próximo parâmetro,
  ou o máximo de u64 ao esgotar a lista. Para um identificador nas fases
  7 e 8, envie em `word` o descritor do valor de origem ou o máximo de u64
  para nome ausente. Avance a lista após cada argumento.
- Para palavras-chave e pontuação, envie o texto em `word` como nas declarações.

O [chamador de teste](../tools/bootstrap/test_flow.py) fornece as tabelas
de nomes e de destinos. O módulo exige listas sem itens vazios.

### Grafo de uma função

O [teste integrado](../tools/bootstrap/test_graph.py) coleta as assinaturas
antes de validar cada bloco com escopo próprio. Isso permite saltos para
blocos declarados depois do uso. A entrada `body` verifica os parâmetros,
os valores locais e os retornos. O módulo `flow` verifica as arestas.

Em [graph.ailig](graph.ailig), `main(action,color,count,visited)` recebe a
ação (0 visitar, 1 sair, 2 concluir), a cor (0 novo, 1 ativo, 2 fechado),
o total de blocos e quantos já foram descobertos. O resultado 1 abre um
bloco e 2 fecha ou ignora um bloco já fechado. Revisitar um bloco ativo
produz 3 (ciclo). Ao concluir, 4 indica blocos inacessíveis e 0 indica
sucesso. Contagens fora dos limites retornam o máximo de u64.

O controlador experimental em Python mantém a pilha, as cores e as tabelas.
A busca começa em `entry`, portanto um ciclo isolado em um componente
inacessível é reportado como inacessibilidade. A validação dos blocos ocorre separadamente para cada função.

### Módulos com chamadas diretas

O [controlador de teste](../tools/bootstrap/test_module.py) lê módulos
`ailig 0.3` de perfil `pure` em duas passagens. Primeiro registra todas as
assinaturas. Depois valida os corpos e coleta as chamadas diretas durante
a resolução dos nomes. Assim uma chamada pode preceder a definição do alvo.

Em [module.ailig](module.ailig), a ação 0 compara dois bytes dos nomes
consecutivos, usando zero para completar o nome mais curto. O resultado
zero pede o próximo par, 1 confirma ordem crescente e o máximo de u64
indica ordem inversa. O controlador rejeita nomes iguais. A ação 1 recebe
o número de exportações e o total de funções, exigindo pelo menos uma
exportação e no máximo o total.

O cursor compartilhado começa em 2 e codifica a linha vezes oito mais
a fase. As fases 2 e 3 coletam assinaturas antes e depois de encontrar
a declaração obrigatória. O segundo argumento codifica a última linha
inclusiva vezes dois mais o bit que identifica essa declaração. O terceiro
é o total de linhas (até 1.048.576). Cada intervalo ocupa pelo menos duas
linhas e deve caber no total. A fase 4 reinicia na linha zero e valida
os corpos. O resultado 5 solicita a análise do grafo.

No módulo, a declaração obrigatória é uma exportação e o grafo inclui
todas as funções. Em cada função, as linhas são relativas ao primeiro
bloco, excluindo o cabeçalho da função e o marcador final. A declaração
obrigatória é o bloco entry, que pode aparecer em qualquer posição.
A travessia parte de entry para detectar ciclos e blocos inacessíveis.

## Reconstrução parcial em Linux x86-64

Execute na raiz do repositório com Python 3.12, dependências do projeto
e GNU binutils, compilador C e libc estática. O último comando também exige namespaces de usuário,
`unshare` e `chroot`. Sem eles, omita `--isolated` para o teste comum.

```sh
python -m tools.bootstrap.native bootstrap/*.ailig
python -m unittest tools.bootstrap.test_native
python -m tools.bootstrap.replay --isolated
```

A primeira linha valida arquivos no subconjunto experimental e devolve
JSON com os resultados. O código de saída é 1 se algum arquivo for
rejeitado. Somente os componentes locais fixos são compilados para
execução. Os arquivos fornecidos como argumentos são tratados como dados.

O [controlador](../tools/bootstrap/driver.py) é independente de unittest.
A [construção inicial](../tools/bootstrap/native.py) usa o parser de
referência em Python e o emissor escalar com suporte específico às
assinaturas dos reconhecedores. O montador e o ligador são GNU as e ld.
A entrada de referência é o código-fonte deste repositório, na linha
iniciada pelo commit 99f5b7b, com as extensões do emissor identificadas por
hash no [registro local](hosted-linux.json). A confiança na ferramenta
inicial e nas ferramentas externas permanece uma premissa.

Nas passagens 2 e 3, o executável anterior lê as seis fontes e
[gera a CIR em C](../tools/bootstrap/cir.inc). O [validador nativo](../tools/bootstrap/check_cir.inc)
verifica os bytes antes da [emissão de assembly](../tools/bootstrap/amd64.inc).
A [reprodução](../tools/bootstrap/replay.py) compara os hashes da CIR e do
assembly por componente, além dos artefatos ELF nas seis passagens de duas
construções em diretórios novos. O parser e o emissor Python de referência
atuam apenas na primeira passagem de cada construção.

O [teste estático](../tools/bootstrap/static.py) repete as transições
distintas observadas na primeira passagem, com os resultados dessa
passagem como referência. Na execução isolada, a raiz contém somente o
ELF estático. O teste comprova execução das transições sem carregador
dinâmico, Python ou Rust. A suíte funcional separada reutiliza os casos
dos testes dos dois runtimes. A CI executa a reprodução comum.

**Limite do M10.** O perfil pure 0.3 rejeita ciclos no fluxo e nas chamadas.
As interfaces dos seis reconhecedores recebem apenas escalares e não oferecem ao compilador
um fluxo de arquivos nem armazenamento redimensionável. A leitura e o armazenamento de tokens já têm suporte nativo. A busca de símbolos e a pilha de travessia também têm suporte nativo.
O bootstrap atual inclui seis reconhecedores, cinco partições de planos e 17 auxiliares de armazenamento. Ainda usa um controlador C.
Ainda é preciso ampliar a cobertura da linguagem e dos diagnósticos,
portar o controlador para AILIG e verificar o compilador completo.

## Reconstrução sem Python e Rust

A partir da raiz, com um executável inicial confiável e um diretório de
saída inexistente, execute em Linux x86-64 com shell POSIX, GCC, cabeçalhos C,
GNU binutils, sha256sum, uname, mkdir, cat, head e cmp.

```sh
sh tools/bootstrap/rebuild.sh ./stage1 ./build-m10
```

O [script](../tools/bootstrap/rebuild.sh) inicia duas séries em diretórios
separados. Em cada série, o estágio 1 gera CIR e assembly dos onze componentes.
O montador cria o objeto e o GCC compila e liga o controlador C. O estágio 2
repete o processo para gerar o estágio 3. Cada leitor aceita os seis módulos,
rejeita uma chamada recursiva e, após a reconstrução, verifica a CIR e compara
a emissão direta com a emissão via CIR. O script compara os quatro executáveis
byte a byte e confere os manifestos de CIR, assembly, objeto e ELF. Qualquer
divergência impede o aceite. Consulte `inputs.txt` e `run*/stage*/SHA256SUMS`.

O [registro da execução](native-linux.txt) foi obtido em uma VM QEMU x86-64
sem rede, Python ou Rust, com kernel Linux 6.12.115, BusyBox, GCC 12.2 e
binutils 2.40 do Debian. A preparação usa Python fora da VM com o ZIP Linux
do [M9](https://github.com/RagnorEsper/AILIG/actions/runs/50195304738).
O script verifica o SHA-256 antes da extração. Usa o parser, o CIR e o
emissor do pacote com adaptação dos símbolos e rótulos. Os auxiliares
lógicos e a conversão limitada a quatro bits evitam operações que o
emissor original não implementa. O pacote M9 não é redistribuído aqui.

```sh
python -I -S tools/bootstrap/prepare_m9.py PACKAGE.zip m9inputs
cmp bootstrap/m9-inputs.sha256 m9inputs/SHA256SUMS
sh tools/bootstrap/from_m9.sh m9inputs ./build-m10
sh tools/bootstrap/test_amd64.sh ./build-m10/stage1/reader probes ./exec-amd64
```

Com entradas confiáveis, a VM monta os onze componentes escalares. O [leitor temporário](#tabela-de-tipos-em-ailig) acrescenta 17 funções de memória antes da ligação do estágio 1.
As duas séries comparam CIR, assembly, objeto e executáveis dos estágios
1 a 3. A igualdade vale para o subconjunto de bootstrap com a mesma
cadeia GNU. O evento 37 de declaration verifica operações de bool, u32 e
u64 e seleciona sequências para o emissor. A ação 87 de module calcula
o quadro de pilha e a localização dos argumentos System V.

### Host Linux e autonomia

A [auditoria de dependências](../project_memory/AUDITORIA_HOST_2027_01_02.md)
distingue a ligação hospedada da ligação direta. Para a segunda, conservar
bootstrap.s ao lado de bootstrap.o. O teste remonta o objeto e usa as e ld
diretamente. O modo `rebuild.sh STAGE1 NOVO_DIRETORIO --no-c` exige
essa ligação após a semente em ambas as cadeias. Ainda falha nos três
símbolos do host. O caminho hospedado permanece disponível sem a opção.

O [runtime Linux](../tools/bootstrap/linux_runtime.inc) entra por _start e chama main
sem CRT no executável completo. Usa open, read, close, write, mmap e munmap.
Ações 7, 15, 23 e 31 de module reconhecem comandos e calculam capacidades.
A entrada aceita 1 MiB de fonte ou 64 MiB de CIR e lê um byte extra para
detectar excesso. A tabela de tokens ocupa até 16 MiB virtuais na mesma
região da fonte. A compilação portátil mantém a via stdio.

```sh
sh tools/bootstrap/audit_host.sh ./build-m10/stage1/bootstrap.o ./audit
python -I -S tools/bootstrap/audit_flow.py PACKAGE.zip
```

O primeiro teste [inclui _start e main](native-output-host.txt) e retorna 1. As ações 95 e
103 do módulo AILIG selecionam limites, modo e prefixos de entrada. O
host em assembly executa a varredura, agrupa tokens e encaminha resultados.
A construção Linux dispensa storage.c. Para a validação e a emissão ainda
são necessárias layout_validate_tokens, layout_freestanding_source e
layout_process_cir.
O segundo reproduz a [recusa do emissor original do M9](native-flow.txt).

### Leitor de tokens independente

```sh
sh tools/bootstrap/test_tokens.sh ./build-m10/stage1/bootstrap.o ./build-m10/stage1/reader ./isolado
./isolado/tokens bootstrap/module.ailig > module.tokens
```

TOKEN_ONLY usa entrada própria e chamadas de sistema do Linux x86-64.
O executável não importa símbolos e emite somente AILTOK01. O teste
compara bytes, diagnósticos e status dos seis componentes e de quatro
entradas de borda. A opção de validação deve retornar 2. A execução
registrada também comparou com o leitor do commit da46009.

### Leitura do CIR canônico

A ação 111 classifica o início de um valor pelos cinco primeiros bytes e
pela profundidade (até 32). As ações 119 e 127 decidem se o leitor deve
avançar, encerrar ou rejeitar uma string ASCII sem escapes (até 128 bytes)
ou um inteiro sem sinal (até 20 dígitos). A verificação semântica dos
valores permanece separada. A ação 135 decide se o próximo byte
fecha o contêiner, inicia uma chave ou valor, separa elementos ou delimita
o valor de uma chave. O estado distingue o primeiro membro do membro
obrigatório após uma vírgula. A ação 143 valida os bytes dos identificadores
de até 96 bytes. A ação 151 recebe um byte de cada chave e retorna 0 para
rejeitar, 1 para aceitar a ordem ou 2 para continuar em prefixo comum.
Zero termina a chave. A ação 159 recebe profundidade e direção (1 entra,
0 retorna). UINT64_MAX marca saída da raiz ou excesso na descida.
O host check_cir.inc mantém 33 quadros indexados de 0 a 32, avança os
bytes e armazena a árvore sem recursão. Os índices sobrevivem a realloc. O escopo é
o CIR do bootstrap.

Para verificar a sintaxe sem depender da rejeição posterior do esquema,
execute após a construção a partir do M9

```sh
cc -static -std=c11 -Wall -Wextra -Werror -Wl,-z,noexecstack tools/bootstrap/test_json.c ./build-m10/stage1/bootstrap.o -o test-json
./test-json
```

### Flow 0.5 para x86-64

O novo emissor usa o validador Flow do projeto, expande até 128 operações
e verifica limites de memória e overflow. Para reproduzir em Linux, use

```sh
python -m ailig.backends.flow_x86_64_0_5 ailig/examples/m7_base.flow > base.s
python -m ailig.backends.flow_x86_64_0_5 ailig/examples/m7_hosted.flow --bindings bootstrap/flow-bindings.json --receipt bootstrap/flow-receipt.json > hosted.s
python -m unittest tools.bootstrap.test_flow_amd64
```

A [ABI](../tools/bootstrap/flow_abi.h) aceita importações read e clock.
O chamador confiável deve verificar o digest aprovado e o índice da
importação, aplicar permissões, registrar e validar cada efeito. Sem
callback a execução para no primeiro efeito. O replay usa apenas valores
do recibo validado antes da emissão. Essa verificação de consistência
não autentica a origem do recibo.

O [recibo](flow-receipt.json) veio da CLI Linux M9 com quota 4, arquivo
input.txt de cinco bytes (hello) e relógio monotônico, seguindo o teste
test_native_dispatch_denial_and_recovery do projeto. O host M9 executou
os efeitos. O [teste Linux](flow-linux.txt) reproduziu 10 com o novo
assembly e testou os dois braços com um callback simulado. O emissor
Flow ainda usa Python na preparação e não integra o leitor pure.

## Leitor estático Linux x86-64

```sh
python -m tools.bootstrap.storage ./ailig-read
./ailig-read bootstrap/module.ailig > module.tokens
./ailig-read --validate bootstrap/module.ailig
./ailig-read --cir bootstrap/module.ailig > module.cir.json
./ailig-read --check-cir module.cir.json
./ailig-read --asm bootstrap/module.ailig > module.s
./ailig-read --asm-cir module.cir.json > from-cir.s
cmp module.s from-cir.s
AILIG_ISOLATED=1 python -m unittest tools.bootstrap.test_storage
```

O leitor Linux lê um arquivo ou a entrada padrão. O [adaptador C](../tools/bootstrap/storage.c)
permanece como referência portátil para testes diferenciais. A função `scan` compilada de AILIG classifica os bytes. O leitor
aceita até 1 MiB de fonte e reserva até 16 MiB para índices. O retorno 1
indica entrada vazia ou erro léxico. O retorno 2 indica erro operacional,
limite excedido ou falha no protocolo. Sem opções, o leitor emite tokens.

Com `--validate`, o mesmo executável valida um módulo experimental do
perfil `pure` a partir de arquivo ou da entrada padrão, sem invocar Python
ou Rust. O resultado `ok` corresponde ao código 0. Os diagnósticos
`invalid`, `cycle` e `unreachable` correspondem ao código 1. Falhas léxicas
podem encerrar a leitura antes da emissão do diagnóstico de módulo.
O modo de validação usa memória adicional para escopos e grafos.

Com `--cir`, o leitor valida a fonte e escreve o JSON canônico da CIR
estruturada 0.3 sem quebra de linha final. O subconjunto de bootstrap usa
`bool`, `u32` e `u64`. A saída inclui descritores ordenados, interface,
corpos, pontos de entrada e os hashes SHA-256 dos objetos sem o próprio
campo de hash. Cada buffer de JSON tem limite de 64 MiB. O leitor só
escreve a saída após a validação independente. O teste compara os bytes
dos seis componentes com os do compilador de referência.

Com `--check-cir`, o leitor verifica a CIR canônica de um arquivo ou da
entrada padrão sem consultar a fonte. Confere os hashes, a interface e os
tipos, as operações, as referências, os retornos, os desvios e as chamadas.
A travessia detecta ciclos e blocos inacessíveis. O resultado é `ok` (0),
`invalid` (1) ou erro operacional (2). A entrada deve usar o formato exato
de `--cir`, sem espaços extras ou quebra de linha final. Este subconjunto
aceita apenas strings ASCII sem escapes e números inteiros sem sinal.
O leitor limita a entrada a 64 MiB, a profundidade a 32 e a quantidade
de elementos JSON a 4.194.304, incluindo as chaves.

As opções `--asm` e `--asm-cir` recebem respectivamente fonte e CIR canônica.
Produzem assembly GNU as para Linux x86-64 com a ABI System V. O emissor
aceita apenas os seis módulos do bootstrap e exige os tipos e as aridades
das entradas públicas usadas pelo controlador. Uma operação sem suporte
ou ABI incompatível encerra a execução com código 1 sem assembly parcial.
A montagem e a ligação ainda dependem de ferramentas externas.

Sem opções, a saída binária começa com `AILTOK01`, tamanho da fonte e número de tokens.
Seguem os bytes originais e registros de linha, evento, deslocamento e
comprimento. Os números são u32 little-endian. A primeira linha é 1 e o
primeiro byte é 0. Linhas vazias e comentários de linha ficam na fonte
sem gerar tokens.

A CLI de validação e as passagens 2 e 3 usam o executável nativo. A
reprodução compara também os hashes dos leitores. O teste isolado coloca
apenas o leitor em uma raiz temporária e envia cada fonte pela entrada
padrão. A construção via storage.py usa Python, cc, cabeçalhos C e binutils.

## Escopos e travessia nativa

A CLI e as reconstruções usam [tabelas em C](../tools/bootstrap/scopes.c)
para associar nomes locais a descritores e nomes de funções e destinos a
índices. Cada bloco abre um escopo independente. Os nomes têm até 96 bytes.
Colisões são resolvidas comparando o nome inteiro. A tabela rejeita uma
segunda definição e cresce até 1.048.576 entradas.

As tabelas guardam os nomes e tipos dos parâmetros de funções, o retorno e
os tipos ordenados dos argumentos de bloco. O adaptador copia uma assinatura
por vez. O código C resolve os destinos e acumula as arestas em ordem de
declaração, em dois vetores de deslocamentos e destinos. A primeira aresta
fecha as declarações. Linhas vazias são preservadas e uma linha encerrada
não pode receber novas arestas. Cada tabela aceita até 1.048.576 parâmetros
e 1.048.576 arestas.

A travessia parte de `entry` nos blocos e de todas as funções no grafo de
chamadas, incluindo as privadas. A busca iterativa mantém cores e uma pilha
com no máximo um quadro por nó ativo. As transições são decididas por
[graph.ailig](graph.ailig). A ação 3 recebe profundidade, índice atual e
limite exclusivo. Na profundidade zero o índice percorre as raízes. Nos
demais níveis percorre as arestas do nó ativo. Os resultados 5, 6, 7 e 8
solicitam, respectivamente, outra raiz, uma aresta, a remoção do quadro
ou o encerramento. O C protege os acessos e limita as solicitações à soma
de raízes, arestas e nós, mais uma para encerrar. A coleta de transições mantém o percurso de
referência em Python.

## Instruções de um bloco

O evento 32 de declaration.body recebe o índice da linha no bloco, o
total de linhas, a quantidade de tokens na linha e a primeira palavra
em little-endian. O cabeçalho block e as linhas let devolvem o próximo
índice. Na última linha, zero indica return com um operando e o máximo
de u64 menos um encaminha jump ou branch ao validador de fluxo. O máximo
de u64 indica erro. C prepara os tokens e verifica os limites de acesso.
Os eventos 11 a 13 continuam reservados aos componentes das operações.

O evento 33 de declaration.body recebe o tipo de token, um indicador de
ponto no identificador, o estado do corpo e zero. A resposta orienta o C
antes de consumir o token. Os códigos 0 e 1 usam o tipo esperado ou
consultam o escopo. O código 2 registra o nome local para a declaração e
consulta o escopo. Os códigos 3 e 4 guardam o literal sem ou com consulta.
O código 5 compara parâmetros, 6 separa uma operação, 7 resolve a função
e 8 lê um argumento. O código 9 ignora o separador. Os códigos 10 a 12
finalizam a linha conforme o estado da chamada. C mantém as tabelas e
ainda percorre os bytes de literais e nomes.

O evento 34 de declaration.body recebe byte (256 para fim), posição no
componente e etapa 11, 12 ou 13. AILIG decide se o byte cabe na palavra
baixa ou alta, fecha o componente ou rejeita o nome. Somente o terceiro
componente admite dez bytes. C empacota os bytes e aplica a transição.
O evento 32 de flow.main escolhe a consulta de condição, destino ou
argumento. A ação 7 de module.main reconhece as cinco opções do leitor
em duas palavras little-endian. O host ainda abre arquivos e mantém os
buffers.

## Buffers do controlador

As ações 15, 23 e 31 de module.main recebem o tamanho usado e a quantidade
adicional. A capacidade cresce até o maior entre 256, o dobro do uso e o
total necessário, limitada a 1 MiB para fonte, 64 MiB para CIR e assembly,
ou 1.048.576 entradas para tokens. Os operandos são verificados antes da
soma. O máximo de u64 indica rejeição. A terminação NUL de saída fica
fora da carga útil. No limite de leitura o host consulta um byte adicional
para distinguir fim de arquivo de excesso.

A ação 39 recebe o deslocamento nos 32 bits baixos e o comprimento nos
altos, seguidos do tamanho da fonte. Retorna o fim exclusivo de um token
não vazio ou rejeita. O C mantém os ponteiros e verifica os limites físicos
antes de acessar a memória. O teste de limites usa a entrada padrão.

    sh tools/bootstrap/test_buffers.sh ./reader

## Linhas físicas de pure 0.3

A ação 55 recebe um byte (256 para fim da entrada) e o estado anterior.
Os estados 0 a 4 distinguem início, primeiro byte, comentário, conteúdo
e espaço após conteúdo. Os resultados 5 e 6 descartam ou enviam a linha
ao reconhecedor léxico e reiniciam a leitura no estado zero. Apenas LF
incrementa a numeração física entre linhas. Espaços internos permanecem
no intervalo original. O caractere # inicia comentário somente quando é
o primeiro byte não branco. Os caminhos freestanding continuam separados.

### Cursor léxico

A ação 63 de module.main recebe a saída de lexeme.scan e o comprimento da
linha sem os espaços externos. A posição é relativa ao início desse trecho.
Para uma transição comum, o resultado é oito vezes a próxima posição mais
um código. Zero mantém o início do token, 1 reinicia o intervalo e 2 emite
o token. Os eventos 3, 4 e 6 consomem o byte atual ao emitir. Os demais
eventos de emissão deixam esse byte para a próxima transição.

Os resultados isolados 3 e 4 indicam fim de linha ou diagnóstico léxico.
O máximo de u64 rejeita uma resposta inválida. O host limita o número de
passos, confere os intervalos antes de acessar os bytes e materializa os
tokens com posições absolutas. A suíte compara todos os pares de estado e
evento de oito bits no último byte e no fim de uma linha de quatro bytes.

### Mensagens do leitor

A ação 71 de module.main recebe um descritor e um índice a partir de zero.
Cada resposta traz até oito bytes ASCII em ordem little-endian. O leitor
descarta os zeros de preenchimento no fim da palavra. Uma palavra zero
encerra a mensagem. O host acumula no máximo 64 bytes e exige LF final
antes de escrever no canal selecionado.

Os descritores 0 a 6 representam, em ordem, sucesso, entrada inválida,
fonte acima do limite, ciclo, bloco inacessível, CIR ou ABI sem suporte e
fonte freestanding inválida. Os blocos de fixed usam a chave formada pelo
descritor multiplicado por nove mais o índice. Os textos esperados estão
em test_native_diagnostics, em tools/bootstrap/test_scopes.py.

Para o diagnóstico léxico, o byte baixo vale 7. Os bits 8 a 28 codificam
a linha (a partir de um), os bits 29 a 49 a posição absoluta em bytes
(a partir de zero) e os bits 50 a 57 o estado do scanner. A função
location usa decimal e prepend para montar os números em até sete dígitos.
O sistema operacional continua fornecendo o texto de falhas ao abrir
arquivos. A ação 79 escolhe canal e código de saída dos diagnósticos. O host trata falhas de sistema e alocação.

Execute o teste a partir da raiz, usando um diretório de saída novo.

    sh tools/bootstrap/test_diagnostics.sh ./reader probes ./exec-diagnostics

## Limite verificado do bootstrap M10

O [registro de reconstrução](native-linux.txt) cobre os seis reconhecedores
e o host C. A comparação de binários não comprova a compilação geral.
O [teste de cobertura](native-probes.txt) usa duas fontes do projeto,
m4_stack_u64 e m9_record_copy. Para recriar as entradas em diretório novo
com a implementação de referência, na raiz do projeto, execute

    python -m tools.bootstrap.probe_inputs probes

Em Linux x86-64 com GNU as, execute para o leitor de cada estágio, usando
um diretório novo por execução

    sh tools/bootstrap/probe.sh ./reader probes ./resultados

O teste monta os dois arquivos de referência antes de verificar o suporte
do leitor. A saída 1 registra uma lacuna e a saída 2 indica erro operacional.
A saída 0 cobre apenas estes testes, sem certificar conformidade completa.

Os três estágios derivados do M9 aceitam ambos os exemplos e seus CIR. O teste de cobertura
verifica a montagem e a aceitação. Para comparar os bytes do CIR e do
assembly e executar os resultados de um leitor confiável em Linux, use

    sh tools/bootstrap/test_memory.sh ./reader probes ./exec-m4
    sh tools/bootstrap/test_records.sh ./reader probes ./exec-m9

### Recortes freestanding 0.4

O leitor aceita as formas canônicas destes exemplos com LF ou CRLF.
Ambas usam uma função main exportada e um único bloco entry. A entrada
CIR é verificada por reconstrução completa, inclusive hashes, portas e tipos.
A CLI oferece --validate, --cir, --check-cir, --asm e --asm-cir. A saída
binária de tokens sem opção continua específica da gramática pure 0.3.

- Memória local. Dois argumentos u64 em ordem de nome, retorno u64,
  aliases ref, u64 e unit, até 256 operações. O evento 35 de declaration.body
  verifica alocação, escrita, leitura, liberação e retorno. A tabela do host
  registra referências liberadas e contabiliza as vivas. O teste executa
  três chamadas, incluindo zero e o valor máximo de u64.
- Registros planos. Um a oito campos em ordem de nome, com tipos u8, u16,
  u32 e u64. Cada campo de entrada é extraído em ordem por record.get.
  record.make escolhe os valores do resultado. O evento 36 confere larguras
  e calcula deslocamentos alinhados. A ABI exige buffers distintos e
  alinhados, com preenchimento de entrada zerado. A execução confere os
  campos, o preenchimento, a preservação da entrada e uma sentinela.

O bootstrap ainda depende de C para interpretar essas duas formas de fonte,
manter tabelas, serializar e conferir CIR e emitir assembly. Os sete pontos
de entrada do próprio compilador continuam escalares e pure 0.3. O suporte
a buffers fixos nos programas gerados não oferece ao compilador acesso a
arquivos ou memória dinâmica. Registros aninhados, referências emprestadas e outras formas de 0.4 ficam
fora destes recortes. O M10 permanece aberto.

## Índice nativo de funções e blocos

Na CLI e nas reconstruções, a biblioteca de escopos recebe diretamente
o fluxo `AILTOK01`. O decodificador em C verifica o tamanho, a ordem das
linhas, os eventos, os limites dos tokens e o cabeçalho do módulo. Um
registro malformado gera erro de protocolo. Um cabeçalho de módulo
incompatível produz o resultado `invalid`. A coleta de transições conserva
o decodificador Python para comparação.

O índice copia as linhas dos corpos e associa cada cabeçalho de função
ao seu `end` e cada cabeçalho de bloco ao próximo bloco ou ao fim da função.
Somente um identificador `end` isolado fecha a função. A validação e a
geração de CIR percorrem os mesmos intervalos. O limite por índice é de
1.048.576 tokens e 1 MiB de texto acumulado.

O índice gera os eventos de cada bloco em um buffer reutilizável. O
cabeçalho recebe o nome `entry` na sequência de eventos, preservando o nome
original no índice. O evento 10 separa as linhas. Um retorno encerra o corpo
com `end`. Saltos e desvios seguem separadamente para a validação de fluxo
depois que os símbolos locais estão disponíveis.

Para `jump` e `branch`, o controlador C lê o terminador diretamente do
índice, resolve as referências locais e consulta as assinaturas dos destinos.
O reconhecedor [flow.ailig](flow.ailig) verifica as transições. O controlador
só grava as arestas depois de validar o terminador inteiro, na ordem da fonte.
O modo de coleta de transições mantém o controlador Python de referência.

Para as assinaturas, o controlador C lê os cabeçalhos do índice e envia
os eventos a `signature` em [declaration.ailig](declaration.ailig). O mesmo
reconhecedor verifica os parâmetros de blocos com um cabeçalho sintético
de função. Só após o aceite completo o controlador registra parâmetros,
tipos e retorno ou identificador do bloco na tabela nativa.

Na validação de módulos, o controlador C percorre os blocos da função e
abre um escopo por bloco. As transições de `body` em `declaration.ailig`
verificam os parâmetros, as declarações locais, operações, chamadas e
retornos. O reconhecedor `value.ailig` valida os literais de texto, bytes e
caracteres. As chamadas entram no grafo do módulo somente após a validação
de todos os blocos e da travessia a partir de `entry`.

Na CLI estática, module.ailig controla as duas passagens e solicita
a análise do grafo de chamadas. O código C mantém as tabelas em memória,
valida cada corpo e executa a travessia. A coleta de transições para
a reconstrução hospedada ainda usa Python.
O relatório `hosted-linux.json` da PR #66 é anterior a esta etapa.

```sh
AILIG_ISOLATED=1 python -m unittest tools.bootstrap.test_scopes
```

O teste isolado executa um ELF estático com os casos de colisão, duplicata,
convergência, ciclo, inacessibilidade e índices inválidos. Os testes no
host verificam crescimento, 128 comparações de travessia e uma cadeia de
20.001 nós. A reprodução compara o hash da biblioteca de escopos em todas
as passagens.

### Quadros e árvore do CIR a partir de 972d290

A ação 167 recebe o byte e um quadro. Os bits 0–2 indicam o estado da
ação 135, o bit 3 indica objeto e os bits 8–39 contêm a contagem de valores
diretos. O estado 4 exige um valor após dois-pontos ou vírgula de lista,
por isso o tipo é necessário. A saída contém o evento nos bits 0–3, o
estado seguinte nos bits 4–7 e a contagem atualizada nos bits 8–39.
Zero rejeita. O evento de fechamento conserva a contagem.
A ação 175 calcula o comprimento positivo em u32 entre início e fim
exclusivo, tanto em bytes quanto em nós. A ação 183 inicia a capacidade
em 128 ou dobra a anterior dentro do limite. Ambas devolvem zero em erro.
O host C mantém a memória, os índices e a execução dos eventos.

### Campos do esquema CIR

A ação 191 compara o byte atual da chave com o da lista de nomes do
esquema. A ação 199 procura um nome exato nas chaves já ordenadas pelo
parser. Em ambas, 0 interrompe sem sucesso, 1 indica igualdade até o fim
e 2 avança um byte. O retorno 3 consome o espaço entre nomes no modo
191 ou pula uma chave menor no modo 199. A ação 207 recebe o tamanho
da subárvore do valor e o número de nós restantes a partir da chave.
Retorna o deslocamento até a próxima chave, ou zero para intervalo
inválido. O host C percorre os ponteiros e fornece os nomes do esquema.

### Tipos escalares do CIR

O evento 38 de declaration.body recebe os oito primeiros bytes de kind
em ordem little-endian, o nono byte, zero e o nome empacotado. O host
exige nove bytes em kind e até oito no nome. O evento exige primitive e
reutiliza declaration.primitive para mapear bool, u32 e u64 em 1, 2 e 3.
Zero rejeita os demais tipos.

O evento 39 de declaration.body compara dois trechos de oito bytes do
identificador textual, com cursor e indicador de presença. O cursor começa
em 8 e vale 8 × tipo + índice do trecho (0 a 7). O evento avança, passa
ao próximo candidato ou retorna 0 a 3. O host verifica o comprimento de
64 bytes, fornece os trechos da tabela validada por identity e confere o
avanço antes de ler novamente. A verificação de identidade permanece em C.

### Validação e emissão após bbaae6b

Os eventos de `declaration.body` recebem quatro palavras após o seletor.
Os nomes ASCII são empacotados em ordem little-endian. O host lê os
campos, verifica a identidade dos descritores e mantém as tabelas.

| Eventos | Decisões em AILIG |
|---|---|
| 40–42 | ABI da função, efeitos, resultado, admissão de portas, limite cumulativo de parâmetros |
| 43–45 | Visibilidade, avanço das entradas, aridade, tipo de retorno e resolução local ou por parâmetro |
| 46–49 | Despacho de operações e terminadores, aceitação de dígitos, limites u32/u64 e acumulação decimal |
| 50 | Registro de primitivos ou encaminhamento de assinatura após verificação da ordem e do perfil |
| 51 | Seleção de 35 instruções escalares. Os sete bytes baixos carregam o mnemônico e o byte alto seleciona um dos 16 formatos de operandos |
| 52–54 | Largura de campos de registro, operações de memória e deslocamentos da movimentação na pilha |

A validação e a emissão consultam as mesmas decisões para constantes,
referências, chamadas e terminadores. O código C ainda mantém os formatos
de operandos, a serialização, a árvore, a tabela de símbolos e o controle
dos percursos. O emissor Flow ainda usa Python.

### Diagnóstico da memória indexada

Após `from_m9.sh`, execute na raiz com o pacote Linux original e um
diretório inexistente para a auditoria de ligação.

```sh
python -I -S tools/bootstrap/audit_buffers.py PACKAGE.zip ./build-m10
sh tools/bootstrap/audit_host.sh ./build-m10/stage1/bootstrap.o ./audit-host
```

A primeira auditoria verifica o pacote antes de importá-lo, compila os
quatro exemplos e todos os auxiliares de armazenamento em CIR, tenta emitir
e montar assembly e consulta os cinco leitores em cinco modos. A opção
`--stage1-only` limita a prova ao estágio 1. O código 0 significa suporte nas rotas testadas,
1 indica capacidade ausente e 2 indica falha de infraestrutura ou do
controle. Nenhum código gerado por esses exemplos é executado.
Veja [o registro da execução](native-buffer-audit.txt).

O controle M4 usa dois escalares e uma célula local. Os casos
[borrowed_cell](../tools/bootstrap/fixtures/borrowed_cell.ailig) e
[indexed_buffer](../tools/bootstrap/fixtures/indexed_buffer.ailig)
exigem uma referência de entrada. O caso
[local_buffer](../tools/bootstrap/fixtures/local_buffer.ailig) preserva a
assinatura escalar, aloca um vetor local de 32 u64 e seleciona um elemento
com índice dinâmico. O frontend do M9 aceita os três casos. O backend
distribuído restringe a entrada a dois u64 com resultado u64 e a alocação
local a uma célula u64. Separar o provedor também não resolve o caso,
pois o backend exclui módulos de memória da compilação particionada.

O resultado acima documenta a revisão histórica. Os leitores atuais são
verificados separadamente na seção de integração nativa abaixo.

### Vetores no backend de desenvolvimento

A partir da base `8454f9d`, o emissor de desenvolvimento
`ailig/backends/x86_64_scalar_0_1.py` aceita os três programas da auditoria
em Linux x86-64. O pacote M9 original continua no caminho anterior. A auditoria histórica usa o ZIP e não mede o emissor
deste checkout. Para executar os testes do novo caminho, use

```sh
python -m unittest -v tools.bootstrap.test_native.BufferTests
```

O subconjunto aceita uma função freestanding com um bloco, retorno u64,
efeito memory e dois argumentos. O primeiro é u64 ou referência única a
u64 ou vetor fixo de u64. O segundo é u64. O programa pode alocar vetores
locais inicializados por literal, indexar, ler, gravar e liberar. A liberação
invalida as referências derivadas. A compilação rejeita uma alocação local
sem liberação. O quadro completo, incluindo temporários, é limitado a
4096 bytes nesta implementação. A inicialização de laboratório aceita
somente entradas escalares.

Para o primeiro argumento por referência, o chamador fornece em RDI uma
região exclusiva, viva, acessível e alinhada a oito bytes, com pelo menos
o tamanho declarado no tipo. RSI contém o segundo argumento e RAX devolve
o resultado. O emissor exige `--terminal-traps`. Ponteiro nulo, desalinhamento,
estouro do intervalo de endereços e índice fora dos limites desviam para
`ud2`. O código não consegue verificar o tamanho real da alocação externa,
se a memória está mapeada ou se outro ponteiro a compartilha.

### Vetores no leitor nativo

O leitor agora reconhece as três formas canônicas em
`tools/bootstrap/fixtures`. A ação 53 reconhece também `ref.index`.
As ações 55–57 de `declaration.body` validam índice e referência, calculam
o quadro arredondando o vetor em pares de u64 e conferem a propriedade
antes da liberação. O host C analisa, armazena e reconstitui a entrada
canônica antes da emissão. A liberação encerra as referências derivadas.

O recorte nativo usa uma função main e um bloco entry, até 256 operações
e no máximo um vetor local inicializado por literal. Os nomes e a ordem
dos aliases seguem os exemplos. O comprimento externo deve estar entre
1 e 2147483647. O quadro local inteiro cabe em 4096 bytes. A escrita
indexada usa ref.index e ref.store. O chamador mantém as garantias de
memória descritas acima.

Após preparar o pacote e executar from_m9.sh, rode

```sh
python -I -S tools/bootstrap/audit_buffers.py PACKAGE.zip ./build-m10 --readers-only
python -m unittest tools.bootstrap.test_native.CleanChainTests.test_rebuild_script
```

A opção --readers-only ainda verifica o ZIP e usa seu frontend para obter
o CIR. Somente a falta de emissão do M9 fica fora do código de saída.
Sem essa opção, o diagnóstico agregado continua retornando 1 porque o
emissor histórico rejeita os três casos. O [registro atual](native-buffer-readers.txt)
separa os dois resultados. A suíte executa o assembly gerado pelos cinco
leitores, compara bytes com o backend de desenvolvimento e verifica
interrupções e entradas inválidas. A integração ainda usa memory.inc.
O próximo passo é mover o tratamento de referências e o planejamento de
acessos para AILIG, mantendo a comparação com o backend de desenvolvimento.

## Tabela de tipos em AILIG

O ZIP M9 aceita o CIR das funções de memória, mas seu emissor não cobre
referências emprestadas. Por isso, `from_m9.sh` liga os seis componentes
escalares com `AILIG_SEED_STORAGE` apenas para criar um leitor temporário.
Ele traduz [slot_read](storage/slot_read.ailig), [slot_write](storage/slot_write.ailig),
[cell_read](storage/cell_read.ailig) e [cell_write](storage/cell_write.ailig).
O [script](../tools/bootstrap/compile_storage.sh) compara o assembly obtido
da fonte e do CIR antes de renomear as entradas. A partir do estágio 1,
os dez componentes são ligados sem essa opção. Cada leitor seguinte recompila
as quatro funções. O [registro](native-buffer-readers.txt) inclui os hashes dos cinco leitores.

O host reserva 258 posições de 64 bits. Com dois parâmetros cabem até 256
operações. Com três parâmetros cabem 255. A assinatura adicional aceita uma
referência única ao vetor e dois u64. AILIG lê e grava por índice.
O evento 58 invalida os tipos de referência e vetor durante a liberação do único
vetor local. O evento 59 valida a ordem dos operandos e devolve deslocamentos
em bytes em três campos de 16 bits, do menos ao mais significativo (referência,
segundo operando e destino). C percorre as posições e escreve as instruções. A igualdade das reconstruções não demonstra autonomia
do host nem suporte a vários proprietários.

### Resolução de referências

O evento 60 recebe os seis bytes iniciais e finais em ordem little-endian,
o comprimento e a quantidade de operações anteriores. Devolve o intervalo
semiaberto de candidatos em dois campos de 16 bits (início alto, fim baixo).
`param:nome` consulta apenas [0, 2) e `nome:value` consulta [2, 2 + quantidade).
O evento 63 usa [0, 3) e [3, 3 + quantidade) para a assinatura de três parâmetros.
Zero indica erro. O nome deve ocupar de 1 a 63 bytes. O host segue os índices devolvidos pelo evento 64
e envia blocos de até oito bytes e os comprimentos totais ao evento
61. O mesmo comparador identifica operações duplicadas.

O evento 62 transforma índices de 0 a 257 em deslocamentos de 0 a 2056
bytes. O host verifica o sentinela, o alinhamento e os limites antes da chamada
e confere o valor devolvido. Em AMD64 System V, `slot_write` recebe a base
em RDI, o índice em RSI e o valor em RDX. A própria função executa
`ref.index`, `ref.store` e `ref.load`. A validação de índice no código gerado
também protege chamadas diretas. Índices inválidos disparam a instrução UD2.
O leitor temporário ainda precisa de uma implementação C para iniciar a tradução.

### Busca e emissão de operações de vetor

O evento 64 recebe o índice atual, o fim exclusivo e o resultado da comparação.
Em caso de acerto devolve o índice com o bit 16 ligado. Em caso de erro ou
esgotamento devolve UINT64_MAX. Caso contrário devolve o próximo índice.
A resolução de parâmetros, a busca de resultados anteriores e a detecção
de identificadores duplicados compartilham essa regra. C acessa as strings e
exige que o índice avance dentro do intervalo.

O evento 65 seleciona uma sequência de até oito instruções, um código por
byte, começando pelo menos significativo. A sequência zero é inválida.
O evento 59 continua responsável pelos deslocamentos. Os códigos são internos
ao bootstrap e não fazem parte do formato CIR.

| Operação | Códigos na ordem de execução |
| --- | --- |
| Alocar | 9 inicializa literais, 10 calcula a base, 6 salva o resultado |
| Gravar | 1 lê o ponteiro, 2 lê o escalar, 7 grava |
| Ler | 1 lê o ponteiro, 8 carrega a célula, 6 salva o resultado |
| Liberar | 11 indica que só há validação |
| Indexar | 1 e 2 leem operandos, 3 compara o limite, 4 desvia em erro, 5 calcula o endereço, 6 salva o resultado |

O host ainda formata as instruções AMD64, expande a inicialização dos
literais e escreve o prólogo e o retorno. A ligação sem o host exige que
o leitor possa manipular documentos de tamanho variável e devolver uma
saída com comprimento e propriedade definidos.

### Saídas de tamanho variável

O [contrato interno](../tools/bootstrap/output.h) contém ponteiro, comprimento
e capacidade em bytes. Recompile os adaptadores junto com o leitor. A linha de
comando e o formato do CIR permanecem iguais. NULL pede validação sem saída.

- Capacidade zero com ponteiro nulo solicita uma alocação ao host. O adaptador
  portátil e ctypes usam esse modo e liberam a saída com layout_output_release.
- Capacidade positiva indica memória emprestada, gravável e separada da entrada.
  O produtor não pode realocar nem liberar a região. Se faltar espaço, retorna
  -2 e não publica o comprimento. Descarte os bytes em caso de erro.
- O comprimento inicial deve ser zero. A capacidade inclui o terminador NUL,
  o comprimento útil o exclui. A rotina de liberação zera o descritor e só
  libera memória do host quando a capacidade é zero.

### M10-A — Memória das saídas no Linux x86-64

A ação 255 de [module.ailig](module.ailig) devolve as capacidades do CIR e do
assembly nos 32 bits baixos e altos, respectivamente. Cada região recebe
64 MiB mais o terminador. A entrada Linux reserva as regiões em um único
mapeamento anônimo gravável sem execução, com páginas sob demanda.

| Modo | Regiões |
| --- | --- |
| Tokens, --validate, --check-cir | Nenhuma |
| --cir | CIR |
| --asm | CIR e assembly |
| --asm-cir | Assembly |

O controlador conserva a base e o tamanho do mapeamento fora dos descritores.
Um caminho comum usa munmap ao terminar, inclusive em erro de escrita ou
validação. Uma falha de mapeamento retorna 2. O modo --asm precisa reservar
128 MiB mais dois bytes de espaço virtual para as saídas, além das entradas
e dos temporários. Limites de endereço baixos podem impedir a execução mesmo
quando o programa é pequeno.

A [auditoria](native-output-host.txt) registra três símbolos externos no objeto
combinado. A saída Linux deixou de depender de layout_output_release. A ligação
completa ainda usa C para estruturas intermediárias e processamento de documentos.
O [teste de reentrada](../tools/bootstrap/test_arena.c) repete sucesso, CIR
inválido e falha em /dev/full sob limite de endereço e força falha de mmap.
O [teste de alocação](../tools/bootstrap/test_output.c) percorre as falhas
das quatro entradas nos modos dinâmico e emprestado usando GNU ld.

### Crescimento dos buffers e finalização do CIR

A ação 215 de [module.ailig](module.ailig) recebe a capacidade nos 32 bits
altos, o comprimento nos 32 baixos e, em outro argumento, o número de bytes
a acrescentar. A capacidade inclui o NUL e o comprimento exclui esse byte.
O par inicial é (0, 0). O resultado informa o novo comprimento, com o bit
32 ligado quando é preciso crescer. UINT64_MAX indica estado inválido ou
conteúdo acima de 64 MiB. A ação 23 calcula a capacidade de crescimento.
O host só atualiza o comprimento depois de produzir os bytes esperados.

A ação 223 valida a posição de inserção do campo de integridade e calcula
quantos bytes deslocar, incluindo o NUL. Zero indica posição inválida.
A ação 231 ordena os campos posteriores à lista de corpos. O host consome
um código por byte a partir do menos significativo.

| Documento | Códigos | Entradas | Campo final de integridade |
| --- | --- | --- | --- |
| Escalar | 1, 2, 4, 5, 6 | Lista do módulo | linked_sha256 |
| Registro | 1, 3, 4, 5, 6 | main | linked_sha256 |
| Memória | 1, 3, 4, 5, 7 | main | memory_module_sha256 |

Os códigos 1 e 4 abrem os campos de entradas e interface. O código 5
copia a interface. O último código seleciona o esquema e o campo de
integridade. O host C ainda aloca e move bytes, formata o texto, calcula
SHA-256 e constrói os corpos e as interfaces. As três importações de
[ligação](native-output-host.txt) continuam necessárias.

### Interfaces e corpos do CIR

A ação 239 escolhe o perfil, a origem do nome da função e o esquema do corpo.
Os três caminhos usam a mesma finalização de interface e de corpo em
[cir.inc](../tools/bootstrap/cir.inc).

| Entrada | Resultado | Perfil | Nome da função | Esquema do corpo |
| --- | --- | --- | --- | --- |
| 1, escalar | 1 | pure | declaração | structured-function-body/0.3 |
| 2, registro | 2 | freestanding | main | structured-function-body/0.3 |
| 3, memória | 258 | freestanding | main | structured-memory-function-body/0.4 |

O byte baixo distingue o perfil e a origem do nome. O bit 8 seleciona o
esquema de memória. Zero indica uma entrada desconhecida.

O host ordena os descritores pelo hash e compara cada candidato com o
último tipo emitido. A ação 247 recebe o comprimento e o resultado dessa
comparação. Ela ignora posições vazias e repetições, identifica o primeiro
item e indica quando inserir uma vírgula. Ordem decrescente em item não
vazio ou comprimento acima de 64 MiB interrompe a emissão. Uma falha ao
montar um descritor freestanding interrompe o processamento antes de ordenar
a lista. A construção das operações ainda usa C. No leitor Linux,
AILIG controla a ordenação, a interpretação de formatos e a aritmética
dos hashes.

### Regiões temporárias no Linux x86-64

O leitor reconstruído usa AILIG_NATIVE_TEMP. A ação 263 recebe os tamanhos
lógicos anterior e solicitado, cada um limitado a 128 MiB por região. Ela
arredonda ambos para páginas de 4096 bytes. O valor anterior fica na metade
baixa da resposta e o novo na alta. UINT64_MAX indica pedido inválido.

A rotina ailig_temp_resize em linux_host.S executa mmap para criar uma
região privada, mremap para redimensioná-la e munmap para liberá-la. Um
pedido dentro da mesma página mantém o endereço. Após expansão bem-sucedida
o endereço pode mudar. Se a expansão falhar, a região anterior permanece
válida. O chamador deve informar a extensão anterior e atualizar o ponteiro
apenas após o sucesso.

São cobertos os buffers temporários JSON, o texto normalizado, as strings,
os nós do parser CIR e os parâmetros de verificação. Os buffers de saída
emprestados continuam separados. O adaptador portátil mantém realloc e free.
O adaptador portátil mantém a busca e a formatação em C. O custo mínimo de uma região nativa não vazia é uma página.
O número de mapeamentos simultâneos também está sujeito aos limites do Linux.

A verificação de identidade lê os dois intervalos canônicos em torno do
campo de integridade. Isso elimina uma alocação temporária do comprimento do
CIR escalar, até 64 MiB. O SHA-256 usa aritmética, acesso às palavras e permutação em AILIG, com percurso dos blocos em C.
O teste de reentrada exercita crescimento, redução, preservação dos bytes,
recusa por limite e falha do sistema sob restrição de espaço virtual.
O teste de propriedade verifica separadamente o adaptador portátil e o
runtime de mapeamentos, inclusive sob falhas simuladas.

### Tabelas de escopos e registros

A ação 271 recebe a capacidade e o número mínimo de itens solicitado. A
primeira alocação reserva oito posições. Cada passo seguinte dobra a
capacidade até atingir o pedido. Zero indica um pedido inválido ou acima
de 1.048.576 itens. A ação 263 converte os tamanhos em páginas no Linux.

A tabela de escopo armazena nomes e valores em posições consecutivas. Cada
entrada do índice de busca guarda o número da posição mais um, deixando zero
para indicar ausência. O índice mantém o dobro da capacidade da tabela.
No limite do Linux x86-64, as posições ocupam 112 MiB e o índice ocupa 8 MiB.
Esses 120 MiB descrevem os dois vetores em regime estável. O índice antigo
ainda existe durante parte da expansão. O formato anterior usava 224 MiB
para o vetor de posições no mesmo limite.

A tabela só substitui o índice antigo após alocar o novo e expandir os dados.
O [teste de falhas](../tools/bootstrap/test_output.c) força cada erro, consulta
as entradas anteriores e repete a inserção. O [teste Linux](../tools/bootstrap/test_arena.c)
preenche o limite, verifica a recusa da entrada excedente e consulta todas
as chaves em ordem inversa com limite de endereço de 192 MiB.

As linhas de tokens compartilham blocos de 64 KiB. Linhas maiores recebem
um bloco próprio e os endereços das linhas existentes permanecem válidos.
Os registros, parâmetros, arestas e estruturas de travessia também usam o
runtime nativo quando AILIG_NATIVE_TEMP está ativo. O adaptador portátil
preserva o caminho de alocação da biblioteca C.

### Busca de símbolos no Linux x86-64

A ação 279 de module.main aplica um passo FNV-1a por byte sem sinal.
A ação 287 calcula a posição inicial. A ação 295 avança uma posição
e volta ao início depois do último balde. A capacidade de registros
deve ser uma potência de dois de 1 a 1.048.576. A tabela tem o dobro
de baldes e sempre há espaço para interromper uma busca sem sucesso.
As ações de índice rejeitam capacidades inválidas com UINT64_MAX.

ailig_bucket percorre nomes de 1 a 96 bytes, inclusive com zeros internos.
O contrato de offsets é conferido na compilação de scopes.c. O runtime
interrompe a execução se receber um índice interno impossível. O adaptador
C ainda valida entradas, insere registros e reconstrói o índice ao crescer.

Com AILIG_NATIVE_TEMP, o leitor usa operações próprias para memcpy, memmove,
memset, memcmp, memchr, strlen, strcmp, strncmp, strchr, strpbrk e strstr.
test_arena.c compara com a libc e força colisões no último balde.
A auditoria de ligação mede separadamente as dependências do objeto C.

### Leitor Linux sem libc

O executável completo e a semente temporária usam AILIG_STANDALONE e
AILIG_NATIVE_TEMP. O link estático com -nostdlib dispensa CRT, libc e
bibliotecas auxiliares do compilador. A entrada _start recebe argc e argv
da pilha, chama main e termina via syscall. As saídas publicadas exigem
buffers emprestados. Os clientes hospedados preservam a opção de receber
saídas alocadas no heap e liberá-las com layout_output_release.

A ação 303 recebe índice e tamanho do heap e devolve o filho esquerdo
ou UINT64_MAX para folhas. A ação 311 recebe valor e base (10 ou 16) e
devolve o último dígito ASCII. A ação 319 classifica um byte como espaço
ASCII (0), caractere de nome de registro (1) ou de tipo sem sinal (2).

[native_text.inc](../tools/bootstrap/native_text.inc) contém heapsort
iterativo e as rotinas restritas aos formatos constantes usados pelos
emissores e pelos leitores M4 e M9. O adaptador portátil conserva qsort,
snprintf, vsnprintf e sscanf. test_arena.c verifica truncamento, fatias
sem terminador, valores extremos, classes de bytes e chaves duplicadas.

Para auditar o artefato após from_m9.sh, execute na raiz do projeto.

```sh
nm -u ./build-m10/stage1/reader
readelf -hW ./build-m10/stage1/reader
nm ./build-m10/stage1/reader | grep -E ' (_start|layout_(validate_tokens|process_cir|freestanding_source))$'
sh tools/bootstrap/audit_host.sh ./build-m10/stage1/bootstrap.o ./audit-sem-c
```

O primeiro comando deve produzir saída vazia. O último exclui scopes.c
e ainda retorna 1 pelas três funções layout_*. O leitor completo incorpora
o código dessas funções e requer um compilador C durante a reconstrução.

### M10-B — Controle da ordenação e conversão numérica

A interface de module.main recebe a ação e duas palavras u64. O caminho
Linux usa as operações abaixo em native_text.inc e sha256.h.

| Ação | Entradas | Resultado |
| --- | --- | --- |
| 327 | Tamanho do heap em u32 e cursor | Tamanho ativo nos 32 bits altos e índice do pai nos baixos. UINT64_MAX inicia o cursor. A redução do tamanho exige trocar a raiz com o primeiro elemento retirado. Zero encerra. |
| 335 | Valor e modo composto por base mais 256 vezes a largura mínima | Até oito dígitos menos significativos em ASCII little-endian. Bases 10 e 16, largura de 0 a 8. O grupo mais alto usa zeros de preenchimento apenas até a largura solicitada. |
| 343 | Valor e base | Quociente após retirar oito dígitos. O leitor precisa de até três grupos para um u64. |
| 351 | Byte e modo | Um aceita o byte e zero encerra o campo. Os modos 0, 1 e 2 aceitam palavra sem espaço, nome e tipo. O modo 256 mais o delimitador para antes dele. NUL sempre encerra. |

As ações 327, 335 e 343 devolvem UINT64_MAX para argumentos inválidos.
O adaptador C mantém os ponteiros, os comparadores, a troca de elementos,
o acesso aos argumentos variáveis e a cópia dos grupos.
A conversão hexadecimal de cada palavra do resumo usa a ação 335 com
largura oito. O cálculo do resumo usa as ações 399 a 439 no leitor Linux. O teste de arena cobre
o vetor abc, zeros internos entre grupos, limites de u64 e truncamento.

### M10-B — Seleção no heap, formatos e campos de resumo

| Ação | Entradas | Resultado |
| --- | --- | --- |
| 359 | Índice esquerdo e três bits de comparação | Os bits 0, 1 e 2 indicam respectivamente esquerdo maior que pai, direito maior que pai e direito maior que esquerdo. Devolve o filho escolhido, com preferência pelo esquerdo em empate, ou UINT64_MAX para parar. |
| 367 | Prefixo após o sinal de porcentagem | Bytes do resultado em ordem crescente de peso indicam comprimento consumido, tipo, base e largura. Tipos 1 a 5 significam porcentagem, string, fatia, unsigned e unsigned long long. |
| 375 | Classe de leitura após a largura | Comprimento no byte baixo e modo da ação 351 acima dele. Aceita palavra, nome, tipo e exclusão de dois-pontos, maior que ou aspas. |
| 383 | Byte decimal e largura parcial | Nova largura até 359 ou UINT64_MAX. O chamador rejeita largura final zero e só permite descarte sem largura para palavras. |
| 391 | Campo de 0 a 4 e grupo de 0 a 3 | Até oito bytes little-endian do prefixo JSON, incluindo a vírgula e a aspa inicial do valor. Ordem dos campos em hash_member — linked, memory_module, type, module e body. |

As ações 367 e 375 recebem os oito primeiros bytes em ordem little-endian
e o nono byte separado. Zero rejeita o formato. Os formatos são constantes
internas dos emissores e leitores. O adaptador percorre os bytes e usa
va_arg conforme o plano. O caminho portátil usa a libc e as chaves literais
para servir de referência.

Para comparar dois leitores confiáveis, execute na raiz do projeto.

```sh
python -I -S tools/bootstrap/compare_readers.py ./anterior/stage1/reader ./atual/stage1/reader
```

O script verifica saída, diagnóstico e código de retorno em cinco modos.
Repete a comparação com truncamentos e substituições de bytes em exemplos
de memória e registros. O corpus atual gera 50 comparações válidas e 330
alteradas. A comparação é de equivalência e não pressupõe que toda alteração
torne a entrada inválida.

### M10-B — Aritmética SHA-256 e composição de documentos

As palavras de 32 bits são empacotadas em pares u64, primeira palavra nos
bits baixos. O código AILIG implementa rotações, as funções sigma,
escolha, maioria, redução módulo 2^32 e soma do estado.

| Ação | Entradas | Resultado |
| --- | --- | --- |
| 399 | (w[i-15], w[i-2]), (w[i-16], w[i-7]) | Palavra da expansão SHA-256 |
| 407 | (e,f), (g,h) | Parcela de T1 sem K e W |
| 415 | (a,b), c | T2 |
| 423 | (parcela de T1,K), (W,d) | (T1, novo e) |
| 431 | Dois pares de palavras | Soma módulo 2^32 em cada metade |
| 439 | Tamanho em bytes, reservado | Comprimento com padding e comprimento da mensagem, até 64 MiB de entrada |
| 447 | Identificador do fragmento de 0 a 14, índice de grupo de 0 a 15 | Até oito bytes ASCII little-endian. Zero encerra ou rejeita. |

Na etapa inicial, sha256.h mantinha o acesso aos dois segmentos, os arrays de palavras,
os oito registradores de estado e a escolha de palavra por índice.
As ações 455 e 463 fornecem constantes e bytes de preenchimento. O caminho portátil preserva a implementação C de referência.
Os vetores de test_arena.c foram calculados com hashlib e incluem
os limites de 55/56, 63/64 e 119/120 bytes, todos os cortes em dois
segmentos até 256 bytes, além de mensagens maiores.

A ação 447 fornece a pontuação e os nomes de esquemas de emissão em
cir.inc. A função emit_fragment reserva espaço e copia os grupos. Os
fragmentos literais continuam no caminho portátil. As operações de
construção de nós individuais permanecem em C.

O ensaio local de 1 MiB com bytes de 0 a 255 repetidos produziu o mesmo
resumo em AILIG, C e Python. O tempo de CPU foi 0,184 s e 0,014 s
respectivamente nos caminhos AILIG e C. Trata-se de uma observação local,
que indica custo de chamadas ainda relevante. Não estabelece uma meta
de desempenho nem uma garantia para outras máquinas.


### M10-B — Constantes, preenchimento e entrada direta SHA-256

A ação 455 retorna pares de palavras, com índices 0 a 31 para as 64
constantes de rodada e 32 a 35 para o estado inicial. Índices fora do
intervalo retornam UINT64_MAX. A ação 463 recebe tamanho e posição,
calcula o byte de preenchimento ou do comprimento em bits e recusa
posições anteriores ao fim da entrada ou além do bloco final.

As funções exportadas shaschedule, shafeed e sharound de bootstrap.module
evitam despacho para as operações mais frequentes. sharound recebe cinco
pares (a,b), (c,d), (e,f), (g,h) e (K,W). Retorna (novo a, novo e).
A função chamadora percorre os blocos. A permutação das palavras passou para shapermute na etapa seguinte.
O código das ações anteriores continua disponível para compatibilidade.
A conversão dinâmica u64 para u32 não é emitida pelo M9 fixado, por isso
o byte de comprimento usa oito deslocamentos constantes.

O emissor admite as entradas públicas SHA com assinaturas fixas.
Uma função privada com o mesmo nome continua privada. A semente deve
fornecer as quatro entradas SHA e main. A comparação com o leitor anterior
usa --added-sha-exports, que permite exatamente as três declarações
de símbolo e seus tamanhos no assembly de module. Todos os bytes de
instruções são comparados.

O ensaio de CPU de SHA-256 é opcional e reproduzível após a construção
do leitor em um diretório de trabalho separado.

```sh
cc -O2 -std=c11 -DAILIG_NATIVE_TEMP -Wl,-z,noexecstack tools/bootstrap/bench_sha.c ./build-m10/stage1/bootstrap.o -o ./sha-native
cc -O2 -std=c11 tools/bootstrap/bench_sha.c -o ./sha-portable
./sha-native
./sha-portable
```

O programa verifica o resumo esperado de 1 MiB, cinco vezes, e apresenta
tempo de CPU médio por MiB. A medição é local, sem meta de desempenho.

Na comparação local com 81867e2, três execuções de cinco hashes de
1 MiB apresentaram medianas de 0,350375 s/MiB para o caminho anterior
e 0,126764 s/MiB para o atual, redução observada de 63,8%. O oráculo C
obteve 0,006513 s/MiB. Houve variação considerável entre as amostras
durante as reconstruções concorrentes. Os números completos constam
em native-output-host.txt.

### M10-B — Composição dos nós escalares

A ação 471 recebe identificador de 0 a 38 e grupo de 0 a 15. Devolve
até oito bytes little-endian de 39 formatos canônicos de tipos,
assinaturas, referências, operações, terminadores, blocos, interfaces
e módulos. Zero indica fim ou identificador inválido. Os formatos
internos são constantes em AILIG e nunca são formados a partir de
tokens fornecidos pelo usuário. emit_node copia os grupos e usa o
renderizador de argumentos variáveis. O adaptador portátil conserva os
formatos literais.

| Ação | Entradas | Resultado |
| --- | --- | --- |
| 479 | Quantidade de tokens, modo (0 operação, 1 chamada, 2 literal) | Primeiro argumento no byte baixo, quantidade nos bits altos, ou UINT64_MAX |
| 487 | Código de símbolo, indicador de renomeação | Forma (1 local, 2 parâmetro, 3 parâmetro renomeado), tipo no segundo byte e índice nos 32 bits altos, ou UINT64_MAX |
| 495 | Aridade, índice | Porta 0 value, 1 left ou 2 right, ou UINT64_MAX |
| 503 | Byte, evento de token | Um se o byte é ASCII seguro no token, zero caso contrário. Evento 2 exige dígito. |

C mantém a coleta de tokens, procura em escopos, passagem de argumentos,
buffers e a coordenação das linhas. A otimização profunda passa para M10.1 após o aceite do M10.


### M10-B — Composição freestanding dos recortes M4/M9

A ação 511 recebe identificador de 0 a 78 e grupo de 0 a 63. Retorna
até oito bytes little-endian dos formatos internos de fonte, CIR e
assembly usados em memory.inc e records.inc. Zero significa fim ou
identificador inválido. A referência portátil freestanding_formats.h
também serve ao teste de cada palavra (inclusive após o fim do formato).
Não é ligada ao leitor nativo. O renderizador e o transporte de bytes
continuam em C. Os formatos de descritores temporários têm comprimento
verificado antes do uso.

A ação 519 recebe a operação (1 alloc, 2 store, 3 load, 4 release,
5 index) e a presença de array (0 ou 1). Retorna UINT64_MAX para
entradas inválidas. Os seis bytes baixos codificam, em ordem:

- Tipo do resultado (códigos M4_*).
- Primeira porta (0 value, 1 reference, 2 index).
- Tipo da primeira porta.
- Segunda porta (mesmos códigos).
- Tipo da segunda porta, zero se ausente.
- Flags: bit 0 literal de array, bit 1 alocação de stack, bit 2 efeito vazio.

A validação estrutural e de vida útil anterior continua obrigatória.
Os controladores C ainda percorrem projeções e operações, coletam
argumentos, mantêm tabelas e escrevem os buffers. A migração não amplia
o subconjunto aceito, nem elimina os três símbolos layout_*.


### M10-B — Células de tabelas e armazenamento SHA-256

As duas novas funções de memória cell_read e cell_write operam sobre
uma referência única de u64, com dois parâmetros ABI (referência e u64).
A leitura ignora o segundo parâmetro; a escrita devolve o valor lido
depois de gravá-lo. O leitor nativo usa essas funções para os valores de
escopos e para os resultados armazenados/consultados pela API de registros.
Não trata uma célula como um vetor de extensão inexistente. O C ainda
aloca as estruturas, resolve seus endereços, percorre as tabelas e mantém
outros acessos diretos. O adaptador de estágio zero é o único que fornece
implementações C dessas quatro funções de armazenamento.

O SHA nativo reserva um vetor real de 258 posições u64. As posições
0–31 guardam pares de constantes, 32–95 guardam as palavras da expansão
e 96–99 guardam os quatro pares do estado persistente. As leituras e
escritas passam por slot_read e slot_write, sem indexação C destas regiões.
A entrada pública shapermute(first, mode, second) devolve um par:
modo 0 seleciona os 32 bits baixos de first, modo 1 seleciona os altos;
os 32 bits baixos de second formam a metade alta. Outros modos retornam
UINT64_MAX. As quatro atualizações de pares de cada rodada usam essa entrada.
O controlador C ainda percorre os dois segmentos e as rodadas, compõe
as palavras de entrada e mantém os pares de trabalho locais. O SHA
portátil independente em C permanece como referência de correção.

A comparação --added-permute permite unicamente os novos metadados
do símbolo shapermute no assembly do módulo. Nenhuma instrução pode
divergir. A suíte verifica as células com sentinelas adjacentes e os
pares de permutação em 2.048 estados, além dos vetores SHA existentes.
A otimização profunda permanece no M10.1.


### M10-B — Assinaturas, estado de grafos e plano de escrita

Cada assinatura mantém duas células u64: resultado e intervalo de
parâmetros (primeiro índice nos 32 bits baixos e quantidade nos altos).
A ação 535 valida o intervalo semiaberto até 1.048.576 entradas e o
empacota; UINT64_MAX indica erro. A leitura das duas células produz
uma visão de valor, sem reinterpretar dois campos u32 como u64.
Todos os acessos de tipo dos parâmetros, resultado da assinatura e
marcação do descritor de função passam por cell_read ou cell_write.
O controlador ainda resolve endereços e copia regiões na realocação.

A interface pública graph_walk permanece com vetores CSR de u32.
O estado interno agora usa células u64: 32 cores de dois bits por
palavra e um quadro por nó ativo (nó baixo, cursor alto). O acesso
às células usa cell_read/cell_write. As ações de bootstrap.graph
controlam posição, leitura, escrita e avanço:

| Ação | Entradas após o código | Resultado |
| --- | --- | --- |
| 11 | Nó, total, reservado | Palavra nos 32 bits baixos, posição de 0 a 31 nos altos |
| 12 | Palavra, posição, reservado | Cor de 0 a 3 |
| 13 | Palavra, posição, cor 0 a 2 | Palavra atualizada |
| 14 | Nó, cursor, total | Quadro empacotado |
| 15 | Quadro, limite exclusivo, total | Quadro com cursor incrementado |

Os planos devolvem UINT64_MAX para intervalos inválidos. Os deslocamentos
usam somente shifts constantes, compatíveis com a semente M9. O C ainda
percorre as raízes, lê os índices CSR, mantém profundidade e orçamento
e administra as alocações. A compactação não altera a classificação
de ciclos, nós inacessíveis e entradas inválidas.

A ação 527 recebe capacidade nos 32 bits altos e comprimento lógico
nos baixos; o segundo argumento é o número de bytes solicitados.
Devolve o comprimento lógico final nos 32 bits baixos e a quantidade
fisicamente copiável nos altos. Preserva um byte para NUL e respeita
INT32_MAX para o resultado lógico. UINT64_MAX sinaliza limite inválido.
native_text.inc usa o plano em write_part e mantém apenas a cópia e
o registro do comprimento. Os formatos internos continuam limitados
a buffers de até UINT32_MAX, incluindo o limite CIR de 64 MiB.

Testes exercitam todos os 32 campos de cor, limites de quadros, intervalos
de assinatura e planos de buffer. A travessia de 70 nós cruza palavras
de cor e verifica ciclo e nó inacessível. Nenhuma extensão à semântica
pública; a otimização profunda continua no M10.1.

### M10-B — Células de 8 e 32 bits

O recorte de memória 0.4 do leitor passa a aceitar referências únicas a
u8 e u32, com dois argumentos e resultado do mesmo tipo escalar.
Apenas ref.load/ref.store são aceitos para essas larguras; vetores e
alocações locais continuam no recorte u64. O leitor verifica a
representação canônica da fonte e do CIR, nulo, alinhamento natural e
extensão de endereço. A entrada escalar é normalizada à sua largura.
As instruções x86-64 de carga e escrita não acessam bytes vizinhos.
A ação 511 passa a fornecer 91 formatos, incluindo os 12 novos.

Os quatro módulos cell8_read, cell8_write, cell32_read e cell32_write
são compilados pelo leitor temporário; os estágios seguintes recompilam
os oito auxiliares sem o fallback C do estágio zero. A interface CSR
mantém u32: leitura das adjacências, raízes e offsets, escrita dos
offsets e raízes, leitura/escrita dos baldes de escopo e comprimento
de nomes passam pelos novos auxiliares. SHA-256 usa cell8_read nas
duas regiões de entrada. Ainda há ponteiros, percurso, alocação,
cópias e montagem de nós em C. M10 permanece aberto.

### M10-B — Endereçamento e quadros da árvore CIR

As ações de bootstrap.module 543, 551 e 559 controlam o deslocamento
de um nó da árvore JSON, o avanço entre irmãos e a atualização do
quadro do parser. A estrutura de nó tem 32 bytes, verificada em C;
os índices não são ponteiros e continuam válidos após realocação.
A ação 543 rejeita índices fora da capacidade (máximo 4.194.304 nós);
a 551 rejeita avanço zero ou maior que a subárvore restante. Ambas
calculam a distância em bytes. C materializa o endereço dentro da
região já alocada. Ponteiros raw/text são mantidos pelo host.

A ação 559 recebe o byte e o quadro empacotado (contagem nos bits
8+, espécie no bit 3, estado nos bits 0–2). Retorna o quadro seguinte
nos bits 8+ e o evento nos oito bits inferiores; zero indica erro.
A ação 167 continua compatível, compartilhando a transição AILIG.
Os metadados u32 (bytes, span, count), os índices e controles u64
dos quadros, e as bases u32 do emissor AMD64 passam por células AILIG.
A travessia das listas de tipos, blocos, operações e argumentos e
dos recortes M4/M9 utiliza os auxiliares de nós. C ainda administra
a região, o percurso, ponteiros e despacho de esquema/operações.

Testes de limites, transições, realocação e ordenação de chaves
continuam em test_json.c. O comando compare_readers.py --cir-mutations
acrescenta 640 mutações determinísticas de CIR ao corpus de regressão.
A otimização profunda continua reservada ao M10.1.

### M10-B — Metadados de tokens e planos de alocação

O leitor conserva o protocolo AILTOK01, incluindo registros de 16 bytes
potencialmente desalinhados. A leitura dos quatro bytes de cada palavra
usa cell8_read, sem reinterpretar um ponteiro não alinhado. Eventos e
comprimentos das células de tokens e contagens e ligações das linhas
usam cell32_read/cell32_write. Os registros de tokens e linhas têm
16 bytes e o cabeçalho do bloco de armazenamento tem 24 bytes,
verificados por asserções de ABI.

| Ação | Entradas | Resultado |
| --- | --- | --- |
| 567 | quantidade, largura | bytes válidos até 128 MiB, ou zero |
| 575 | extensão alinhada, capacidade alta/uso baixo | capacidade de novo bloco alta ou zero; deslocamento baixo; UINT64_MAX inválido |
| 583 | quantidade de tokens, bytes dos textos | extensão da linha arredondada a 8 bytes, ou zero |
| 591 | tamanho da fonte, quantidade de registros | tamanho de AILTOK01 completo, ou zero |
| 599 | comprimento alto/deslocamento baixo, evento alto/tamanho baixo | fim exclusivo do registro, ou UINT64_MAX |
| 607 | deslocamento alto/linha baixa, fim anterior alto/linha anterior baixa | validade da ordem e não sobreposição |
| 615 | flags end/block, função aberta | 0 comum, 1 abertura, 2 fechamento, 3 bloco; UINT64_MAX inválido |

Os limites são validados antes da multiplicação. O plano de alocação
é compartilhado pelas tabelas; o plano de bloco decide reaproveitamento
ou criação, preservando páginas de 64 KiB e blocos maiores quando
necessário. C ainda chama o alocador, materializa os ponteiros, copia
os bytes, mantém cursores e escolhe as operações semânticas. A
serialização do CIR permanece parcialmente em C. M10.1 permanece
reservado à otimização profunda.

### M10-B — Programas de serialização de operações e terminadores

A serialização escalar de CIR usa pequenos programas de até oito
bytes em u64 (primeira instrução no byte baixo), fornecidos em AILIG.
O host interpreta apenas os códigos conhecidos, aplica os formatos
canônicos já registrados e publica referências e vínculos.
A ordem dos campos JSON permanece idêntica.

| Ação | Entradas | Resultado |
| --- | --- | --- |
| 623 | quantidade de tokens, modo 0 operação/1 chamada/2 constante | programa de emissão, UINT64_MAX inválido |
| 631 | palavra do terminador, quantidade de tokens | programa de return/jump/branch, UINT64_MAX inválido |
| 639 | quantidade de tokens, índice de fechamento do primeiro braço | três índices de 21 bits: fim verdadeiro, alvo falso, início falso |
| 647 | extensão de argumentos, ordinal | deslocamento do argumento; UINT64_MAX-1 fim; UINT64_MAX inválido |
| 655 | byte, comprimento restante | remover zero inicial apenas quando resta outro dígito |
| 663 | palavra, evento alto/comprimento baixo | 1 bool, 2 u32, 3 u64, 4 call, 5 true, 6 false, 0 outros |

Nos programas 623, os códigos 64 e 65 solicitam a emissão das referências
e a publicação do vínculo. Nos programas 631, os códigos 64–66
solicitam referência, argumentos verdadeiros (ou jump) e argumentos
falsos. Os outros códigos selecionam formatos da ação 471.
O passo 639 verifica os limites antes de formar os ponteiros de
branch. A ação 647 aceita listas vazias ou de extensão ímpar.
A ação 479 continua fornecendo a aridade e início dos operandos;
a ação 495 seleciona as portas escalares. C ainda localiza tokens,
formata texto, resolve endereços e executa o despacho dos programas.
A serialização de parâmetros, funções e blocos conserva coordenação
C residual. M10.1 continua reservado à otimização profunda.

### M10-B — Assinaturas, parâmetros e agregados escalares

Sete ações deslocam a coordenação das declarações escalares para AILIG,
sem mudar os formatos de CIR nem a ABI do leitor. Os planos abaixo só
são usados depois da validação da fonte. Valores fora dos limites são
recusados antes da aritmética de ponteiros.

| Ação | Entradas | Resultado |
| --- | --- | --- |
| 671 | tokens, modo 0 bloco/1 função/2 exportada | índice do primeiro parâmetro no byte baixo, quantidade acima |
| 679 | ordinal, tipo 0–2 + 3 se renomeado | código de vínculo baixo, programa JSON alto |
| 687 | fim alto/início baixo, modo alto/limite baixo | próxima linha, incluindo end no modo função |
| 695 | extensão de bloco, reservado zero | programa de emissão do bloco |
| 703 | lista 0 assinatura/1 interface/2 itens de bloco/3 corpos, ordinal | programa com separador opcional e item |
| 711 | estado de colisão, categoria de token 0–3 | 0 normal, 1 encontrou value, 2 renomear |
| 719 | palavra, evento alto/comprimento baixo | 1 export, 2 value, 3 param, 4 dois-pontos, 5 seta, 0 outros |

Planos inválidos retornam UINT64_MAX, exceto a classificação 719 que
retorna zero para tokens não reconhecidos. A ação 671 aceita listas
vazias e não vazias, incluindo o separador ausente no último parâmetro.
A ação 679 preserva o código de vínculo com tipo nos dois bits baixos
e posição do parâmetro (base um) acima. A ação 695 ordena os campos
nome/operações/parâmetros/terminador e seu fechamento. A ação 703
controla separadores e publicação de itens; a 687 verifica avanço e
limites dos cabeçalhos. O host continua resolvendo os endereços,
percorrendo linhas, ordenando blocos, alocando buffers e executando as
instruções de emissão. A fixture aggregate_serialization.ailig cobre
uma função sem parâmetros, blocos sem operações, parâmetros múltiplos,
colisão entre value/param, chamada direta e referências renomeadas.

O próximo recorte é a emissão AMD64 e a validação/serialização CIR
residual, incluindo a coordenação de estruturas freestanding (M4/M9).
A auditoria de ligação ainda identifica os três serviços layout_*;
M10.1 continua reservado à otimização profunda.

### M10-B — Emissor escalar AMD64 orientado por AILIG

A emissão escalar usa o banco AILIG de 45 formatos (39 formatos
de instruções, rótulos e símbolos, mais seis nomes de registradores)
e o manifesto de 11 exportações da ABI do bootstrap. Os textos
hosted em amd64_formats.h são oráculos de comparação, não entradas
do leitor nativo. A tabela de exportações é materializada uma vez
por módulo. O host interpreta os programas, aplica argumentos
já validados aos formatos e resolve escopos e ponteiros.

| Ação | Entradas | Resultado |
| --- | --- | --- |
| 727 | formato 0–44, índice da palavra 0–15 | fragmento de até oito bytes little-endian, zero no fim |
| 735 | exportação 0–10, campo 0–4 | dois fragmentos de componente, dois de função, argc baixo/optional alto |
| 743 | base de pilha em bytes, quantidade de slots | próxima base alinhada a 8, até 32 MiB |
| 751 | terminador 1 return/2 jump/3 branch, reservado zero | programa de emissão de terminador |
| 759 | tamanho da área de argumentos, ordinal | classe alta (0 registrador, 1 primeiro na pilha, 2 seguintes), índice/deslocamento baixo |
| 767 | tamanho do quadro, ordinal | classe alta (0 registrador, 1 pilha), índice/deslocamento baixo |
| 775 | operação 0 escalar/1 chamada/2 literal, aridade | programa de emissão e publicação de vínculo |
| 783 | flags 1 trap/2 exportação, reservado zero | programa do epílogo |

Os planos 743–783 retornam UINT64_MAX em caso inválido. Os bancos
727/735 retornam zero para índices fora da faixa. A ação 87 continua
calculando o tamanho do quadro/área de chamada e o evento 51 fornece
mnemônicos e formas de operandos. 759/767 preservam os seis registradores
System V, o alinhamento de 16 bytes e os offsets após o endereço de
retorno; 743 impede deslocamento fora dos limites. O programa 751
define a sequência de braços; 775 define literal, chamada ou operação
escalar, registro do vínculo e escrita do resultado. 783 seleciona
retorno, trap e metadados de exportação. A representação GNU as e a ABI
permanecem inalteradas. O teste test_amd64.sh executa uma chamada com
nove parâmetros e operações verificadas.

O host C ainda mantém percurso de nós CIR, materialização de escopos,
buffers, argumentos e programas, além de validação e coordenação
freestanding. Os três layout_* permanecem; M10 não está concluído.
M10.1 continua reservado à otimização profunda.

### M10-B — Programas de validação semântica do CIR escalar

O consumidor independente de CIR usa um banco AILIG de 32 textos
de schemas, listas de campos, perfis e nomes de portas. Os textos
em cir_validation_text.h são a referência hosted; o leitor nativo
recebe os fragmentos do módulo AILIG. Os programas de validação
mantêm a ordem canônica, o algoritmo SHA-256 e o contrato fail-closed.

| Ação | Entradas | Resultado |
| --- | --- | --- |
| 791 | identificador 0–31, índice 0–15 | fragmento de texto little-endian, zero no fim |
| 799 | operação 0 escalar/1 call/2 const, aridade | programa da forma, validação de operandos e publicação |
| 807 | terminador 1 return/2 jump/3 branch, tipo de resultado 1–3 | programa de forma e verificação de arestas |
| 815 | índice/flag de assinatura, extensão da árvore | índice marcado ou UINT64_MAX |
| 823 | tamanho alto/deslocamento da chave baixo, deslocamento do hash alto/tamanho baixo | sufixo alto/prefixo baixo para SHA-256 |
| 831 | tipo resolvido, tipo esperado | tipo 1–3 se iguais, zero caso contrário |
| 839 | forma e ordinal/tipo | identificador do nome de porta ou tipo no banco |
| 847 | flags 1 schema memória/2 perfil freestanding/4 null, reservado zero | 1 escalar, 2 memória, 3 registros, 0 inválido |
| 855 | comprimento alto/componente baixo, byte | ação baixa, componente no byte seguinte, comprimento alto |

799/807 usam o primeiro byte como identificador de forma mais um,
seguido das verificações e serviços de publicação. 815 delimita o
índice antes de materializar o ponteiro de assinatura. 823 verifica
os intervalos da identidade antes de excluir o membro de hash, sem
copiar o documento. 855 controla a separação dos componentes do opcode,
inclusive os dois bytes extras do sufixo. 799, 807, 815, 823, 839 e
855 retornam UINT64_MAX em caso inválido.
A ação 847 mantém a precedência dos esquemas freestanding sobre
a rejeição de null no CIR puro. O C ainda percorre nós, aloca,
resolve escopos, compara textos, aplica os programas e coordena
a validação de módulos e a reconstrução freestanding.

compare_readers.py --cir-mutations inclui 32 casos negativos com
identidades de corpo, interface e módulo recalculadas conforme
necessário, além de dois controles positivos. Assim a rejeição de
tipos, portas, chamadas e destinos de saltos não é mascarada
por um hash desatualizado. Os três serviços layout_* ainda
dependem de C. O próximo recorte é a coordenação de M4/M9;
M10.1 mantém a otimização profunda.

### M10-B — Coordenação freestanding M4/M9

O fluxo de reconstrução canônica usa um programa AILIG de cinco
estágios (quatro quando não há saída). O host materializa os dados,
executa serviços e compara os bytes canônicos antes de publicar.
A validação e a emissão conservam as interfaces e os estados de erro
anteriores, inclusive normalização CRLF e LF final.

| Ação | Entradas | Resultado |
| --- | --- | --- |
| 863 | flags 1 registro/2 CIR/4 saída, reservado zero | programa de extração/validação/reconstrução/comparação/emissão |
| 871 | contagem acima do bit 12, flags third/array/unit nos bits 8–10, parâmetro no nibble 4, largura baixa; comprimento | slots altos a partir do bit 8, aridade baixa |
| 879 | operação, largura baixa/parâmetro no nibble 4/array e unit nos bits 8–9 | 0 fluxo comum, 1 alocação local, 2 índice, 3 release especial |
| 887 | largura de origem alta/largura baixa, alinhamento alto/tamanho baixo | alinhamento no byte 2, tamanho no byte 1, offset no byte 0 |
| 895 | largura alta/offset baixo, máscara de bytes ocupados | máscara atualizada de 64 bits (intervalo inválido preserva a máscara) |
| 903 | deslocamentos destino/escala/ponteiro empacotados, base | 1 se alinhados e dentro do quadro, 0 caso contrário |

863, 871, 879 e 887 retornam UINT64_MAX para entradas inválidas
do contrato. 863 mantém a comparação canônica antes de qualquer
emissão, tanto para M4 quanto para M9. A ação 871 calcula a aridade
e os slots antes de reservar o quadro; 879 escolhe a rota de vida
útil sem resolver referências; 887 calcula o avanço e o maior
alinhamento sem materializar campos. 895 elimina a tabela local de
64 bytes de padding ao representar os bytes ocupados em um u64.
903 verifica os offsets antes de imprimir instruções AMD64.
A fixture record_padding.ailig cobre oito campos e quatro larguras.

O C ainda extrai campos, normaliza bytes, resolve nomes, faz
alocações, percorre objetos, aplica os programas e emite formatos.
Os três serviços layout_* permanecem. Esta etapa não mede desempenho
nem comprova autonomia; M10.1 continua após M10.

### M10-B — Composição real de memória e aritmética

A ação 911 identifica exatamente os dois fragmentos little-endian de
oito bytes de `u64.add.wrapping` (retorna 6; zero para outros).
A ação 519 inclui o programa de emissão do nó escalar com portas
left/right u64 e efeitos vazios. O recorte M4 aceita essa soma somente
entre valores u64 resolvidos, no interior do caminho de buffers ou de
referência emprestada de largura 8. Não admite referências como
operandos escalares nem literais diretos nessa operação. O backend
de desenvolvimento em Python implementa o mesmo recorte para
comparação independente. A ABI e o schema de memória 0.4 não mudam.

O nono auxiliar `bootstrap/storage/cell_add.ailig` é recompilado em
todos os estágios: lê, soma módulo 2^64, grava e retorna o novo valor.
O host usa a função para sete atualizações de contadores de escopos,
parâmetros, arestas, blocos de tokens, linhas, bytes e tokens. Os
limites continuam sendo verificados antes da atualização. O fallback
C fica restrito à semente. Não se trata de operação atômica.

**Gate de composição:** `python -m tools.bootstrap.audit_composition READER`.
O caso positivo compara fonte, CIR e assembly do novo auxiliar e
rejeita um operando referência com identidades recalculadas. Os dois
casos em `tools/bootstrap/fixtures/gaps` possuem CIR válido pelo
frontend hosted, mas o leitor nativo e o backend de desenvolvimento
não conseguem baixá-los:

- `borrowed_cfg`: passagem de referência emprestada entre blocos;
- `two_borrows`: referências únicas independentes de entrada.

O gate retorna 1 para uma lacuna, e não conta falha da ferramenta
como rejeição. A persistência dessas limitações impede portar os
percursos reais de nós, buffers e escopos. A rota necessária é um
lowering integrado de memória + escalares, com parâmetros de bloco,
múltiplas referências, proveniência/bounds, chamadas e posteriormente
loops limitados (não apenas novos programas de despacho). O M10
continua aberto; os três serviços layout_* ainda dependem de C.

A avaliação local de desempenho é registrada em
[native-composition-performance.txt](native-composition-performance.txt).
Ela não substitui o marco M10.1 nem generaliza uma comparação com C.


### M10-B — Caminhos de referências emprestadas

A ação 511 passa a fornecer os formatos 91–108 para parâmetros,
arestas, checagens de ponteiros e blocos de execução. O validador
M4 e o backend hosted admitem uma função exportada com dois
parâmetros iniciais (referência única u64 e u64 ou referência única
u64), e até oito blocos consecutivos ordenados com dois parâmetros
tipados por bloco. Apenas ref.load, ref.store e u64.add.wrapping;
arestas jump ao próximo bloco, sem junções, chamadas ou ciclos.
Os valores ativos de referência só podem vir dos parâmetros, não
de resultados escalares; duplicar uma referência única na aresta
é rejeitado. Slots de destinos disjuntos asseguram movimentos
paralelos; entradas nulas, desalinhadas, intervalos com overflow e
dois ponteiros idênticos disparam trap. Isso não verifica memória
externa mapeada: o chamador conserva a obrigação de fornecer
referências válidas, únicas e acessíveis. Sem garantia de atomicidade.

O décimo auxiliar cell_copy lê a origem, encaminha valor e loan
para outro bloco e grava o destino; reaproveitado quando o controle
de linhas inicia uma função em layout_add. O fallback C existe
somente na semente; os estágios posteriores compilam o próprio
auxiliar. O C ainda contém extração, verificação do caminho,
coordenação e materialização dos slots. Não é autonomia plena.

O gate antigo borrowed_cfg/two_borrows passa em todos os modos;
borrowed_swap comprova troca da posição de referências e cell_copy
combina ambos os recursos. A auditoria `--supported-only` exige os
casos promovidos, rejeição de referência duplicada com hashes
recalculados, execução real e traps. O gate integral permanece
aberto: borrowed_branch gera CIR hosted válido, mas demonstra que
a ramificação condicional com referências ainda não é compilável.
Próximo recorte: booleanos, branches e proveniência em junções;
depois chamadas, mais portas e repetição limitada. Os três layout_*
continuam presentes; a otimização profunda continua em M10.1.

Reconstruções e medições de CPU atuais: [native-borrowed-paths.txt](native-borrowed-paths.txt).
Os cinco ELF são idênticos. Os três serviços C continuam presentes.

## M10-B — Grafos de empréstimos

O recorte anterior de cadeias foi ampliado para DAGs alcançáveis de até
oito blocos, três parâmetros internos e frame de até 4096 bytes. Cinco
comparações unsigned produzem bool; branches, jumps e junções conservam
loans únicos por caminho. Não há ciclos, referências produzidas como
valores escalares, alocação dinâmica, chamadas ou garantia de memória
externa acessível. As ações 919/519/511 fornecem reconhecimento, planos
e formatos; o C ainda coordena o grafo e materializa os slots.
cell_replace, 11º auxiliar, migra leitura/comparação/escrita condicional
de descritores de função. A fonte borrowed_repeat desdobra três passos
e não altera a semântica normativa acíclica.

O gate promovido exige os caminhos anteriores, branches, junções,
repetição fixa, cell_replace e rejeições re-assinadas. O gate integral
continua bloqueado por borrowed_call, com CIR hosted válido, mas
lowering indisponível nos dois backends. Chamadas gerais exigem
identidade por corpo, assinaturas e validação de loans entre funções;
para ciclos, evoluir o contrato versionado. Permanecem os três serviços
layout_*. M10 não está concluído.
Evidência: [native-borrowed-dag.txt](native-borrowed-dag.txt).

## M10-B — Chamadas com empréstimos

O recorte agora admite até quatro funções ordenadas, apenas main
exportada; callees (ref,u64) ou (ref,ref) retornam u64. Main também
admite (ref,ref,u64). Cada corpo tem identidade canônica própria,
interface comum, até oito blocos alcançáveis e 4096 bytes de frame.
Chamadas diretas usam ABI AMD64, loans distintos e grafo acíclico.
Sem retorno de referências, move, alocação, recursão ou chamadas
indiretas. O C ainda coordena extração, grafos e materialização;
a ação 511 fornece os formatos AILIG 123–140.

cell_start é o 12º auxiliar, composto por main e assign; substitui
as duas operações de inicialização dos campos block/function em
layout_add. O gate promovido inclui borrowed_call, borrowed_chain,
borrowed_load e cell_start. O gate integral ainda retorna 1 em
borrowed_return, válido hosted, mas com referência de resultado
fora do recorte. A alternativa borrowed_load retorna a leitura
escalar, sem escapar do empréstimo. A generalização exige análise
interprocedural e iteração dinâmica exige evolução do CIR 0.4.
Os três serviços C continuam presentes. Nenhum benchmark novo.
Evidência: [native-borrowed-calls.txt](native-borrowed-calls.txt).

## M10-B — Retorno de referências

Callees de dois ou três argumentos agora retornam u64 ou uma
referência única u64 derivada de empréstimos de entrada; main
continua retornando u64. Análise de chamadas bottom-up, máscaras
locais por bloco (distinct por caminho) e máscaras de origens
possíveis de entrada (resumo) impedem aliases simultâneos em
chamadas ou arestas, mesmo com nomes SSA diferentes. A ação 927
substitui origens de retorno por argumentos concretos; 511 oferece
formatos 141–146. const.value u64 é suportado. Sem move/free,
alocação própria, origens alheias aos parâmetros ou ciclos.

cell_mark, 13º auxiliar compilado, migra marcação de descritores e
incremento de contador no check_interface. mark retorna o loan do
contador, main lê esse valor. borrowed_return, borrowed_select,
borrowed_distinct e demais casos promovidos passam. O gate integral
agora falha em borrowed_owned (CIR hosted válido, mem.alloc/mem.free
em DAG de empréstimos não emitidos). borrowed_scratch funciona com
scratch fornecido pelo chamador, não é alocação própria. Iteração
dinâmica exige evolução do contrato acíclico CIR 0.4.
Os três serviços C continuam presentes; M10 não concluído.
Evidência: [native-borrowed-returns.txt](native-borrowed-returns.txt).

## M10-B — Propriedade de memória stack

O recorte freestanding agora admite mem.alloc/mem.free de células u64
stack/local/native sem capability, inclusive proprietários transportados
por arestas e emprestados a chamadas que retornam ref. Cada alocação
estática tem oito bytes próprios no frame fora dos slots SSA. A prova
acompanha identidade única, conjunto de proprietários vivos e origens
de aliases; valida igualdade de propriedade nas junções, proíbe perda
em arestas, free de emprestado/alias, double free, use-after-free e
escape/retorno com recursos vivos. mem.free é revogação estática:
não emite desalocador nem garante limpeza dos bytes. Limites: até cinco
alocações estáticas por função (bits 3–7 da ABI 927), 510 slots totais,
frame até 4096 bytes. Junções com proprietários de origem diferente
são rejeitadas conservadoramente.

borrowed_owned, borrowed_owned_call e borrowed_owned_branch passam
os cinco modos e execução. O gate integral agora falha em borrowed_heap:
CIR válido, mas heap com capability exige contrato de alocador,
autorização e lifetime; não simular heap com stack. Próximos bloqueios:
iteração dinâmica (CIR 0.4 acíclico), portas/identidades ampliadas e
migração de armazenamento/percursos variáveis. M10 segue aberto.
As três importações layout_freestanding_source, layout_process_cir e
layout_validate_tokens e 13 auxiliares AILIG permanecem; nenhum serviço
C foi removido nesta etapa. Sem benchmarks; M10.1 após M10.

Evidência: [native-borrowed-ownership.txt](native-borrowed-ownership.txt).

## M10-B — Leitura de bytes e dependências do host

Migração dirigida às três importações C: o backend memory 0.4 passa
a baixar arrays emprestados de bytes de extensão fixa (1..2^31-1),
ABI (ref<array<u8,N>>,u64)->u64, corpo reto, sem escrita nem escape.
ref.index checa limites, ref.load amplia a leitura de um byte para
o slot sem ler bytes adjacentes, u8.to-u64.wrapping e operações u64
const/add/mul/or compõem o valor. Os três formatos novos 147–149
pertencem ao banco AILIG (ação 511). word_read e word_read8 são os
14º e 15º auxiliares recompilados. read_word em decode_rows/layout_decode
usa o primeiro; token_word e cir_word usam ambos via packed_word
com extensão comprovada. O C mantém a seleção de tamanho e a cauda
de 1–3 bytes, sem formar um empréstimo maior que a entrada real.

Auditoria de ligação sem scopes.c: ainda exatamente três importações.
- layout_validate_tokens: decodificação de palavra migrada; resta
  iteração de registros, materialização de linhas, tabelas e DFS.
- layout_process_cir: leitura/empacotamento de palavras migrado; resta
  árvore JSON variável, validação, hashing e emissão de documentos.
- layout_freestanding_source: leitura de palavras pela extração migrada;
  resta normalização/cópia variável, análise de operações e emissão.
Não substituir essas funções por wrappers que escondam C.

Estado anterior (superado em parte): os slices de bytes eram
rejeitados, o CIR 0.4 proibia ciclos e borrowed_heap não tinha ABI
nativa. A etapa seguinte resolve o primeiro bloqueio.

Evidência histórica: [native-byte-arrays.txt](native-byte-arrays.txt).

## 2026-12-27 — M10-B: slices de bytes com extensão dinâmica

Resolvido o recorte byte_span: slice<u8> usa ABI SysV AMD64
(base, comprimento, índice[, valor]), com resultado u64.
Os backends de desenvolvimento e nativo emitem o mesmo assembly:
slice.index checa índice < comprimento, base não nula para extensão
não vazia e ausência de overflow do último endereço; slice.length
lê a extensão em slot privado. O chamador garante que a extensão é
real, e que a escrita possui exclusividade. NULL + 0 é permitido
para consultar comprimento, não para acessar bytes. ref.load,
ref.store, conversões explícitas u8/u64 e composição escalar são
suportadas; escrita restrita a exatamente uma referência derivada,
sem escape e sem chamadas. Acesso a mais de um empréstimo derivado
com escrita segue rejeitado. Não generalizar para qualquer slice.

span_read e span_write são os auxiliares AILIG 16 e 17; as caudas
de packed_word (tokens, CIR, freestanding) usam a extensão real.
A normalização de fonte usa span_write para newline final e NUL.
O laço de cópia ainda pertence a C. Nenhuma das três importações
layout_validate_tokens, layout_process_cir, layout_freestanding_source
foi eliminada. Na etapa seguinte, avançar para iteração limitada e heap com
autoridade explícita. Não relaxar a proibição de ciclos do CIR 0.4;
aproveitar o contrato de fuel do plano hospedado, com estado e
invariantes de propriedade verificáveis. Não fornecer allocator
implícito quando o programa pede capability:heap.

Evidências: bootstrap/native-byte-spans.txt.
Contratos subsequentes: bootstrap/native-runtime-contracts.md.
M10 continua aberto; benchmarks e otimização profunda ficam no M10.1.

## 2026-12-27 — M10-B: heap autorizado e iteração nativa limitada

Heap v1: mem.alloc/free de u64 local/native com capability heap em
DAGs acíclicos. Até cinco sítios de alocação; uma função exportada
(ref,u64)->u64, sem calls internos nem mistura com stack. O símbolo
físico `ailig_entry_heap_v1` exige contexto e callbacks allocate/release
explícitos. Null, desalinhamento e alias com região emprestada ou
heap viva provocam trap; a análise de propriedade rejeita uso após free,
dupla liberação, perda de proprietário e junção incompatível.
O provedor Linux usa mmap/munmap via assembly; não há alocação C
implícita. Falhas são traps terminais, sem unwind. Os três casos
borrowed_heap, borrowed_heap_multi e borrowed_heap_branch passam
os cinco modos, e o gate integral de composição passa.

Iteração v1: executor nativo de filtro de bytes com dois intervalos
reais não sobrepostos, fuel explícito, lookahead de um byte e
resultado (written,status). A regra AILIG normalizebyte retira
somente CR de CRLF. O leitor estático substitui a antiga cópia
normalizadora C por esse percurso; o host portátil mantém adaptação.
O formato CIR 0.4 continua acíclico. Ação 511 fornece formatos
156–162; ação 735 inclui a nova exportação.

Não declarar autonomia plena: os 17 helpers de armazenamento
permanecem, mais a nova função pura normalizebyte. O heap ainda é
restrito a células u64, não a regiões/slices proprietários dinâmicos.
O filtro não representa loops gerais com memória. Priorizar
generalização para arrays/resize e estado de iteração tipado,
depois materialização de AILTOK01, DFS e árvore JSON, mantendo as
provas de propriedade. Três importações C continuam na ligação.
M10 aberto; M10.1 depois; nenhum benchmark realizado.
Ver bootstrap/native-runtime-contracts.md e bootstrap/native-runtime-v1.txt.


## 2026-12-27 — M10-B/C: região variável e iteração limitada

ABI runtime v1: base, bytes, geração e loan exclusivo; resize/liberação
por grant explícito, dimensão pela ação 567, serviço Linux pela 263.
Falhas preservam o descritor; sucesso inválido do provedor é trap.
Tabelas e buffers temporários usam adaptadores; cores e pilha DFS
mantêm descritor persistente até fim do loan. Runners scalar_until e
byte_prefix com fuel executam ações AILIG 271 (crescimento), 119 e 127
(strings/números CIR). Os loops C correspondentes permanecem apenas
no controle portátil. Sem alteração nos 17 helpers ou na CIR 0.4.
O lowering de heap ainda é u64; a região de runtime não prova aliases
brutos nem oferece iteração tipada composta. Próxima frente: estado
de iteração com memória e prova interprocedural para materialização
real de AILTOK01, DFS, árvore JSON e emissão. Os três layout_* ainda
dependem de C. M10.1 depois, sem benchmarks.
Ver [contratos](native-runtime-contracts.md) e
[evidências](native-regions-v1.txt).


## 2026-12-27 — M10-B/C/D: estado composto e plano de grafos

Máquina de palavras v1: 16 registradores u64 privados, até oito
regiões u32/u64, grants com extensão e permissão, validação antes
da execução, fuel por instrução, bounds, aritmética verificada.
A ação 16 de bootstrap.graph.main fornece 111 instruções em
seletores AILIG acíclicos, PCs 0 (validação CSR) e 29 (DFS).
Ações 0–3/11–15 governam as transições. O executor assembly é
genérico; C nativo mantém apenas configuração e lifetime do
scratch no graph_walk. O mesmo plano verifica DAGs freestanding
de até oito blocos e quatro funções com scratch em pilha, sem
dois fechamentos transitivos C. A materialização CSR e a análise
de proveniência permanecem C. O controle portátil continua
independente. Isso migra coordenação de grafos usada pelos três
layout_*, mas não elimina ainda nenhuma das três importações.
Não confundir a ABI de planos com lowering geral de loops na
CIR 0.4; regiões estáveis por plano, sem resize interno. Avançar
na materialização AILTOK01, árvore JSON, e estado/effects de
região tipados. M10.1 depois; nenhum benchmark.
Ver bootstrap/native-runtime-contracts.md e
bootstrap/native-word-machine-v1.txt.

## 2026-12-27 — M10-B/C/D: regiões próprias e materialização CSR

Máquina de palavras v2 mantém compatibilidade v1 e adiciona
RESIZE/COUNT com propriedade privada ao plano, grant explícito,
preservação do prefixo, novo intervalo zerado e liberação automática
em toda saída normal. Falha de recurso é status 3; violações do
provedor/limpeza são terminais. Ação 17 aloca cores compactadas e
cresce pilha DFS sob demanda; ação 22 usa raízes implícitas.
Ações 18/19/20 materializam CSR de máscaras e ação 21 preenche
intervalos delimitados de offsets. C não coordena mais a vida do
scratch DFS no caminho nativo. Controle portátil permanece.
Os três imports layout_freestanding_source, layout_process_cir e
layout_validate_tokens ainda existem. Próxima frente: transferência
segura de propriedade para registros AILTOK01 e árvore JSON
persistentes, representação por offsets, resolução de símbolos,
efeitos tipados e emissão. V2 não exporta propriedade nem prova
lowering geral. Sem benchmarks; M10.1 posterior.
Ver bootstrap/native-runtime-contracts.md e
bootstrap/native-word-machine-v2.txt.

## 2026-12-27 — M10-B/C/D: transferência e índice AILTOK01

Máquina de palavras v3 adiciona PUBLISH terminal de um slot próprio
explicitamente designado (descriptor zero, disjunto), depois da limpeza
dos demais. HALT e falhas não publicam; o chamador recebe owner v1 e
deve liberar pelo mesmo provedor. V3 aceita bytes somente leitura e
READ_LE32 com bounds de quatro bytes; v1/v2 preservados.
Ação 23 (56 instruções) valida registros AILTOK01 e materializa
[evento, comprimento, offset de fonte, fim de linha em palavras],
compartilhando as ações 599/607; ação 24 empacota argumentos.
layout_validate_tokens nativo usa a região transferida, reserva a
tabela de linhas exata, cria views em lugar e empresta a fonte sem
copiar texto ou alocar scratch de linhas. A API layout_decode mantém
semântica de cópia. Prologue, adaptação para ponteiros, links, nomes,
semântica e emissão ainda requerem C; nenhum import foi eliminado.
Próxima frente: remover adaptação/links C, árvore JSON por offsets
com owner explícito e efeitos de região tipados; os três layout_*
ainda não ligam independentemente de scopes.c. Sem benchmarks.
Ver bootstrap/native-runtime-contracts.md e
bootstrap/native-word-machine-v3.txt.

## 2026-12-27 — M10-B/C/D: materialização da árvore JSON CIR

READ_PREFIX (20) delimita leitura little-endian de 1–8 bytes,
com padding sem overread; grants de bytes até 128 MiB preservam
o contrato CIR de 64 MiB. Ação 25 de graph.main: plano AILIG de
189 instruções, classificação/prefixos/ordenação e transições
compartilhadas com module.main; ação 26 normaliza a aspa de
delimitação para comparar chaves. Pilha de quadros própria, tabela
de nós por offsets com crescimento e publicação v3. Sintaxe,
depth, ordem, bytes/span/count e flag null são definidos no plano.
cj_parser retém owner e adapta views para o consumidor legado
sem segunda tabela de nós; libera ao fim inclusive falhas.
Controle portátil C preservado. 1.566 casos diferenciais e 516
oráculos independentes de metadados passaram. O editor de plano
é opcional e não integra reconstrução.
Permanecem os três imports layout_*; prologue/links de tokens,
conversão para ponteiros, lookup/schema, resolução de nomes,
proveniência, emissão e lowering geral de efeitos tipados são
próximas frentes. Sem benchmarks; M10.1 posterior.
Ver bootstrap/native-runtime-contracts.md e
bootstrap/native-json-index.txt.

## 2026-12-27 — Consumidores de offsets e índice de símbolos

A árvore JSON nativa passa a manter nós preorder compactos de 24 bytes
(três palavras, offsets/bytes/span/count/ordinal), com cabeçalho único.
Não há conversão por nó para ponteiros; C resolve endereços sob demanda
e delimita a cópia de strings. Ação 25: 192 instruções; ação 27 ajusta
capacidade em palavras com o mesmo limite de nós.
PAIR_PREFIX (v3/21) compara dois grants de bytes com eventos escalares,
limites e combustível por par. Ação 28 (60 instruções) governa
lookup/schema, retornando índice relativo; ação 29 (38 instruções)
governa rehash FNV-1a e sondagem linear sobre novo índice de símbolos.
Alocação/publicação do índice permanece transacional em C; falhas não
invalidam tabela anterior. Controle portátil C preservado.
Permanecem os três imports layout_*; próximos passos incluem prologue/
links dos tokens, inserção/busca de símbolos no host, validação
semântica, proveniência e emissão. Não declarar autonomia até ligação
sem scopes.c. M10.1 posterior; sem benchmarks nesta migração.
Ver bootstrap/native-offset-consumers.txt e native-runtime-contracts.md.

## 2026-12-28 — Resolução de símbolos e vínculos AILTOK01

Ação 33 migra busca ordenada por FNV-1a e sondagem linear, valida
slot IDs, compara nomes binários em grupos de até oito bytes.
Ação 35 grava slot e bucket por grants separados; regra 34 empacota
comprimento e primeiro grupo; 37 calcula stride de slot validado.
A rotina especializada ailig_bucket em AMD64 foi removida.
Ação 39 consome índice AILTOK01 da ação 23, valida as três linhas
do prologue, materializa start/count/next das linhas com regra 615
e classificação 38. C apenas adapta views e controla os owners;
o decoder externo portátil permanece como controle independente.
Os três imports layout_* permanecem: falta migrar coordenação
semântica, proveniência, reconstrução/emissão e lowering geral
de efeitos tipados. A eliminação deve ser comprovada por ligação sem
scopes.c; não por ocultação dos símbolos. Sem benchmarks, M10.1
posterior. Evidência bootstrap/native-symbol-rows.txt.

## 2026-12-28 — Agenda semântica e eventos normalizados

Ação 40 (67 instruções) materializa três palavras de metadados por
linha AILTOK01 (start/count, next/flags, primeiro token); regra 47
classifica export/entry. Ação 41 (50) calcula tamanho e terminador
por declaration.body/32 (regra 48); ação 42 (34) materializa seletores
de tokens e separadores/entry/end. C resolve views no buffer de eventos.
Ação 44 (54) publica agenda de módulo/função por fases, usa module.main
(regra 45), limita requests e preserva ordem de falhas por sentinela.
C executa os requests individuais de declaração, corpo e grafo;
não há callbacks que escondam a semântica toda dentro do runner.
API externa copia e mantém controle C. Custo de storage adicional:
24 bytes por linha e até count+1 palavras u32 por agenda.
Próxima frente: migrar registro de tipos/parâmetros, validação de
operações/terminadores, resolução de operandos/proveniência e emissão.
Três imports layout_* permanecem; M10.1 posterior, sem benchmarks.
Evidência bootstrap/native-semantic-schedule.txt.

## 2026-12-28 — Assinaturas, parâmetros e literais

Ação 51 (133 instruções) governa a leitura do cabeçalho AILTOK01
original: nome, ordenação lexical de parâmetros, transições decimais
de capacidade e sufixo sintético de bloco. Regra 50 despacha somente
a transição escalar declaration.signature; regra 49 empacota bytes.
Publica descritores de estado final, quantidade, tipo e ordinal.
Ação 52 (59) transforma os descritores em registros de parâmetros
de 112 bytes, com extensão exata e nomes copiados por READ_PREFIX.
Ação 53 (19) valida payloads emprestados byte a byte com a regra 54
(value.main), consumindo inclusive o evento final. O caminho portátil
mantém o laço C independente; a rota estática Linux não os usa.
C ainda concede regiões, aplica records_put (registro persistente),
resolve escopos, agenda requests e materializa views. Descritores
ocupam até 16+16*min(tokens_do_cabecalho,limite) bytes; a área de
parâmetros ocupa 112*quantidade bytes, ambas liberadas no retorno.
Próximo: retirar os laços de operandos, operações pontuadas e fluxo
de validate_block/layout_flow; depois proveniência, emissão e lowering
geral de efeitos tipados. Três imports layout_* permanecem, M10 aberto.
Otimização profunda em M10.1; sem benchmarks durante a migração.
Evidência: bootstrap/native-signature-plans.txt.

## 2026-12-28 — Corpos, fluxo, pré-emissão e capacidade

Na rota Linux, as ações 57 (52 instruções), 60 (357) e 62 (153)
controlam cursor, componentes de operação pontuada, operandos, tipos
esperados, argumentos e terminadores. O host executa requests delimitados
de lookup, registro de chamadas, binding e validação de payloads; não
percorre esses elementos como no caminho portátil independente.
A ação 65 (68) valida texto e inventaria tipos escalares antes da emissão
CIR; a ação 67 (23) compara nomes por regiões de bytes delimitadas.
C ainda concede regiões, publica registros persistentes, materializa
views e emite saídas. Não é lowering geral de efeitos.

O perfil nativo de memória passa de 4 funções/8 blocos para 31 de cada,
com controle CSR AILIG e duas cores por vértice em u64. O backend Python
acompanha o limite; portas e células permanecem inalteradas.
Casos reais aceitos até 31 e rejeitados em 32. O bloqueio estrutural
agora é a representação fixa de adjacência, alcance e proveniência:
bit 31 é reservado; ampliar sem bitsets dinâmicos introduziria overflow.
A área temporária fixa cresceu, limitada por asserção de 128 MiB;
dimensionamento fino e performance ficam para M10.1.

Próximo: representação dinâmica delimitada para grafos/proveniência,
emissão e lowering de efeitos tipados. Permanecem os três imports
layout_validate_tokens, layout_process_cir e layout_freestanding_source.
M10 aberto: ligação sem scopes.c e reprodução independente pendentes.
Evidência: bootstrap/native-body-effects-and-capacity.txt.

## 2026-12-28 — Topologia dinâmica e transições de proveniência

Superado o limite artificial de 31 vértices. Ação 72 (58 instruções)
valida CSR, calcula graus de entrada e publica a ordem topológica em
fila de tamanho exato; CFG exige raiz única entry, chamadas usam todas
as raízes e ordem invertida para resumir callee antes do caller.
A representação usa índices u32 e arrays de tamanho do grafo, sem
máscaras por identidade de vértice. O controle portátil executa
Kahn independente; o controle Python usa seu ordenamento de dependências.
Blocos agora têm regiões de armazenamento por função, crescem sob
ownership explícito e são liberados mesmo em falha. Os tipos de
assinatura repetidos são compartilhados durante a emissão.

Ações 73 (33 instruções), 74 e 75 governam cursor e transições de
empréstimo/propriedade por operação: origem viva, alocação, free,
não-alias de argumentos e substituição de origem do retorno. O
host materializa registros de três palavras e estados compactados,
publica identidades de free e aplica junções/terminadores e saída.
As máscaras de oito bits restantes designam somente as duas origens
de argumento e até cinco células locais (ABI), nunca vértices.

Validados módulos de 64 funções dependentes e 255 blocos/510 slots
com execução nativa, e junção em 74 blocos nos dois caminhos.
Permanecem limites formais de CIR memória 0.4 (64 funções, 4096
blocos totais, 10000 operações) e frame escalar de 4096 bytes;
65 funções e 256 blocos de dois slots são rejeitados. Não se alterou
o schema congelado nem o limite de profundidade do intérprete.
Plano 72 testado até 1025 vértices; isso não amplia o perfil CIR.
Regiões dos blocos mantêm orçamento agregado de 128 MiB; a
folga de storage por bloco e a performance são frentes M10.1.

Próximo: migrar junções/terminadores de proveniência, materialização
e emissão de CIR/freestanding e lowering geral de efeitos tipados.
Três imports layout_* continuam, ligação integral sem scopes.c e
reprodução independente pendentes. Sem benchmarks.
Evidência: bootstrap/native-dynamic-topology.txt.

## 2026-12-28 — Junções de proveniência e agenda de emissão nativa

Ações 76 (35 instruções) e 79 (65) agora governam a entrada de
blocos, junções, transferências de origem/proprietário, estado vivo e
retornos. Regras 77/78/80/81 empacotam slots, verificam autoridade,
não-alias e combinam origens. A concessão por vértice tem oito células
u32 (três origens, três proprietários, live, initialized); AILIG lê
e escreve diretamente os estados no percurso topológico. O host fornece
índices de alvo/slot e tags, sem executar os laços semânticos de
proveniência na rota Linux. O caminho portátil independente mantém
essas verificações como controle.

Ações 83 (31 instruções) e 86 (79) governam as solicitações de emissão
de operações e terminadores do perfil de memória emprestada. Regras
84/85 escolhem a sequência e empacotam índice de operação/célula;
o plano expande verificações de células heap. A ação 86 calcula
transferências de slots, offsets, condição, salto e retorno. C liga
as solicitações admitidas às funções de fragmentos tipados e símbolos;
não escolhe a ordem de instruções pelo opcode nessa rota.
Grants temporários: até dez palavras u64 por operação de um bloco,
30 células u32 por terminador, sem nova alocação persistente.
O prólogo/epílogo e os demais perfis de emissão permanecem C.

Os testes confirmam CIR e assembly idênticos ao controle para os
casos promovidos, inclusive 64 funções e 255 blocos, negativos de
alias/ciclo tardios, heap, e 256 oráculos de junção. Não houve
mudança de contrato, de limites formais nem benchmarks.

Próxima frente: generalizar emissão de solicitações tipadas para
outros perfis e reconstrução CIR, converter materialização de campos
e efeitos de saída em lowering nativo explícito. Os três imports
layout_* permanecem; autonomia exige ligação integral sem scopes.c,
reprodução independente e gate completo da reconstrução corrente.
Evidência: bootstrap/native-provenance-emission.txt.

## 2026-12-28 — Emissão de perfis escalares, buffers, bytes e registros

A ação 87 (99 instruções), a regra 88 e o empacotamento 85
governam a sequência de fragmentos do perfil escalar de memória,
buffers fixos, arrays de bytes e spans. O plano agenda prólogo,
operações, expansão dos literais e retorno. A ação 89 (130
instruções) agenda a emissão de registros: marca a ocupação dos
campos de entrada em células u32, encontra padding, zera o destino e
seleciona cópias de 1/2/4/8 bytes na ordem canônica.
Os grants temporários são limitados por operação, pela capacidade
de 512 literais e pelos 64 bytes/8 campos de registros; não há nova
alocação persistente. O C fornece descritores validados, resolve
offsets auxiliares por regras AILIG e liga solicitações a fragmentos,
incluindo formatos por largura. A rota portátil anterior permanece
como controle independente.

A migração ainda não elimina os três símbolos C de entrada.
A reconstrução e serialização CIR, prólogos de funções emprestadas,
materialização de campos, ligação dos efeitos de saída e orquestração
da validação continuam frentes M10; não antecipar benchmarks M10.1.
Evidência: bootstrap/native-profile-emission.txt.

## 2026-12-28 — Agenda de serialização CIR e projeção de registros

Ações 90 (124 instruções), 92 (117) e 93 (142), regra 91 e
empacotamento 85 migram a sequência de emissão canônica para
memória escalar, buffers, arrays/spans de bytes, DAGs emprestados
e registros. A regra 91 normaliza os descritores das operações
de bytes, chamadas e constantes; a regra 519 já existente fornece
os descritores das operações de memória restantes. A ação 90
agenda atributos, operandos, expansão de literais, delimitadores,
tipos de resultado e encerramento. A ação 92 agenda cabeçalhos,
parâmetros, operações e terminadores, incluindo a ordem canônica
false/true dos argumentos de desvios. A ação 93 agenda descritores,
projeções, seleção de campos e identifica tipos primitivos únicos
pela ordem da primeira ocorrência de largura já validada.

O C fornece metadados e nomes válidos, materializa as solicitações
em fragmentos tipados, resolve hashes e mantém a publicação
transacional; a lógica portátil anterior permanece como controle.
Grants temporários limitados a 10 palavras por operação + 514
para literais, 40 por bloco e 64 por agenda de registro, sem nova
alocação persistente. A validação completa e a ABI não mudaram.

Próxima frente: ordem e deduplicação de descritores das interfaces
gerais, montagem de assinaturas, efeitos de selagem/publicação e
prólogos emprestados; então substituir as três entradas C por
orquestração produzida em AILIG. A ligação sem scopes.c ainda falha
nos três imports layout_*. Gate integral de reconstrução e reprodução
independente pendentes. Sem benchmarks durante M10.
Evidência: bootstrap/native-cir-emission.txt.

## 2026-12-28 — Frente vertical: primeira entrada C, extração freestanding

Prioridade operacional M10: eliminar integralmente a necessidade de
layout_freestanding_source, depois layout_process_cir e
layout_validate_tokens, compartilhando a infraestrutura necessária.
Não contar renomeação de símbolos, wrappers ou trampolins que ainda
dependam de scopes.c como remoção de uma dependência.

Ações 94/95/96 (87/35/39 instruções) agora executam o scanner de
campos com atribuição parcial, busca/contagem exata de padrões e
leitura de inteiros/listas de literais. Reutilizam políticas de
escaneamento do módulo e validação/acumulação de u64 da declaração.
A ação 99 (47 instruções) e regra 100 constroem diretamente em AILIG
o índice de linhas normalizadas: triplas u32 de início, comprimento
e classe. A publicação usa V3 com concessão de região própria,
dimensionamento exato pelo número de LF e transferência somente
após consumir todo o texto e conferir a quantidade de linhas.
Memória, DAGs emprestados e projeções de registros consomem esse
índice; a busca textual de rota também utiliza os planos.
C aplica os spans às estruturas existentes e vincula efeitos
de memória; caminho portátil preservado como controle independente.

A entrada C ainda não foi eliminada. Restam materialização e
propriedade dos descritores m4/borrowed/projection, validação
semântica das operações de memória simples/bytes, montagem geral
de interfaces/assinaturas e orquestração dos efeitos de saída.
A próxima frente vertical é transferir esses descritores e a
validação de operações para AILIG e concluir a orquestração
freestanding; não declarar import removido antes de ligação real
sem sua implementação C. Gate integral/reprodução independente
pendentes; não realizar benchmarks antes do M10.1.
Evidência: bootstrap/native-source-extraction.txt.

## M10 — políticas de memória, nomes e layout (2026-12-28)

Ações 101/102/110/112 de graph.ailig executam a validação de
tipos e empréstimos locais (incluindo expiração e retorno),
operações de bytes/slices (incluindo exclusividade de escrita),
busca exata de nomes em regiões de bytes somente leitura e cálculo
de offsets/alinhamento/tamanho dos registros. Regras 103/104/105/111
classificam opcodes, assinaturas, pares de tipos e stride; bindings
106–109 e 113–114 reutilizam as regras de declaração/módulo.
C materializa metadados de operações, valida cabeçalhos e nomes,
resolve campos de projeção, vincula regras e copia offsets.
As validações anteriores continuam no perfil portátil.

Stage1 e stage2/run1 reconstruídos do M9 real são idênticos.
230 comparações CLI, oráculos diretos positivos/negativos, runtime,
composição, execução de memória/registros e falhas de alocação
passaram. Auditoria de ligação confirma os mesmos três imports.
Próximo: transferir materialização/propriedade de descritores,
interfaces/assinaturas e orquestração de efeitos freestanding;
depois eliminar layout_freestanding_source por ligação integral.
layout_process_cir e layout_validate_tokens continuam na fila.
Gate integral e reprodução independente ainda pendentes; sem
benchmarks nesta etapa. Evidência: bootstrap/native-memory-policy.txt.

## M10 — blocos emprestados e assinaturas (2026-12-28)

Ações 115/116/117 de graph.ailig (119/24/61 instruções)
controlam a evolução da tabela de tipos de blocos emprestados,
checagem de operandos/chamadas e ordinais/contagem de alocações,
compatibilidade de portas e ausência de aliases em arestas,
deduplicação das seis formas de assinatura e seleção de export.
O host fornece metadados de operandos resolvidos e descritores;
a máquina escreve tipos, ordinais e vínculos de assinatura.
A versão C portátil permanece como controle.

Stage1 reconstruído do M9 real. 230 comparações CLI e 252 fontes
mutadas (249 rejeitadas), oráculos diretos, composição, runtime,
injeção de falhas e tokens raw aprovados. A ligação sem scopes.c
confirma três imports C. Ainda restam materialização/ownership de
descritores e regiões, coleta de metadados/CSR, cálculo de frames,
acabamento de interfaces e coordenação dos efeitos freestanding.
Priorizar o percurso integral de layout_freestanding_source antes
de layout_process_cir e layout_validate_tokens; não maquiar imports
com wrappers. Gate integral e reprodução independente pendentes.
Sem benchmarks. Evidência: bootstrap/native-borrowed-types.txt.

## M10 — descritores, CSR, frames e máquina V4 (2026-12-28)

Ações 118–123 de graph.ailig (23/31/43/30/25/29 instruções)
extraem arestas de chamada diretamente dos descritores, geram CSR
dos blocos, calculam bases/frames/ABI heap, validam limites globais
e offsets do grafo de funções, materializam campos textuais e
separam/restauram delimitadores. Reutilização da ação 110 para
nomes de funções, blocos e campos de projeção.

Impedimento estrutural resolvido nesta frente: V3 só permite
concessões de bytes de leitura. V4 acrescenta concessões fixas
graváveis, WRITE u8, WRITE_LE32 e WRITE_PREFIX de 1–8 bytes,
com limites exatos, rejeição de truncamento, alias e controle.
V1–V3 preservadas; bytes owned ainda não admitidos. Instrução
inválida não escreve parcialmente; escritas anteriores não são
revertidas. O primitive host continua assembly, não um wrapper C.
Frames agora escrevem bases nos próprios descritores via V4;
scan_fields aplica spans sem memcpy e a orquestração de fonte
não altera delimitadores em laços C. Alocação e propriedade
dos descritores, vinculação de efeitos e emissão ainda no host.

Stage1 reconstruído do M9 real. 1112 comparações (230 CLI,
252 mutações e 630 normalização/terminação), oráculos V4 de
limites/página protegida, runtime, composição, memória/registros,
falhas de alocação e tokens raw aprovados. Três imports diretos
permanecem. Próximo: usar V4 para materializar mais descritores
m4/borrowed/projection, ownership e interface/efeitos freestanding,
até ligar sem layout_freestanding_source; demais imports depois.
Gate integral e reprodução independente pendentes. Sem benchmarks.
Evidência: bootstrap/native-descriptor-csr-v4.txt.

## M10 — operandos, arestas e capacidade: compactação do bootstrap

Ações 124 (114 instruções) e 127 (65) materializam operandos
e arestas de fonte diretamente nos descritores V4; ações 125/126
classificam operações/chaves e 128 define crescimento limitado
dos descritores borrowed. Extração de literais, referências,
callee, heap, argumentos e destino sai dos laços C; lista de
literais mantém o plano existente. O perfil C portátil é preservado.
O host ainda possui/aloca regiões, coordena efeitos e emissão.

Bloqueio real: graph.ailig atingiu 1.069.527 bytes e o stage1
rejeitou a entrada acima de 1 MiB. Seletores gerados compactados,
sem alteração das palavras de instrução preexistentes nem do
limite do leitor. Fonte final: 792.457 bytes; guard no gerador.

Stage1 reconstruído do M9 real; 1.112 comparações funcionais
(230 CLI, 252 mutações, 630 normalização), oráculos de operandos,
arestas e crescimento, runtime, composição, memória/registros,
falhas de alocação e tokens raw aprovados. A ligação sem scopes.c
ainda exige os três imports diretos. Próximo: ampliar a migração
da travessia e materialização dos descritores, decodificação CIR,
ownership e efeitos até eliminar layout_freestanding_source;
depois layout_process_cir e layout_validate_tokens.
Gate integral e reprodução independente pendentes; sem benchmarks.
Evidência: bootstrap/native-source-operands-growth.txt.

## M10 — roteamento e sequência de descritores freestanding (2026-12-28)

Ações 129/130 (78/80 instruções) materializam cabeçalhos de
operações/funções e parâmetros de blocos borrowed com grants V4.
Regras 131/132 classificam tags e acumulam flags do roteamento.
Ação 133 (208 instruções) classifica a fonte e conta funções em
uma única passagem de bytes. Ação 134 (85 instruções) valida a
sequência de funções/blocos/operações e reusa a coluna kind do
índice de linhas para publicar requests com índices explícitos.
Não há nova tabela ou alocação para o schedule; offsets e
comprimentos das linhas são preservados. O host vincula e possui
regiões, aloca descritores e executa efeitos; C portátil preservado.

Corrigida a truncagem de imediatos do gerador; valores fora de
32 bits são rejeitados antes da codificação. graph.ailig:
878.563 bytes, ainda abaixo do limite de 1 MiB.

Stage1 reconstruído do M9 real; 1.102 comparações (220 CLI,
252 mutações, 630 normalização/terminação), 512 combinações de
roteamento, oráculos de headers e schedules (incluindo fronteiras
255 blocos/256 operações), runtime, composição, memória/registros,
falhas de alocação e tokens raw aprovados. A auditoria de ligação
ainda encontra três imports C. Próximo: transferir materialização
dos demais descritores (M4/projection e CIR), propriedade e
coordenação de efeitos até eliminar layout_freestanding_source;
depois layout_process_cir e layout_validate_tokens.
Gate integral e reprodução independente pendentes; sem benchmarks.
Evidência: bootstrap/native-source-headers-schedule.txt.

## M10 — proprietário de bytes V5 e saídas nativas (2026-12-28)

Bloqueio estrutural da eliminação dos imports C: V4 só escreve
em concessões fixas de bytes; o plano não pode adotar/redimensionar
um buffer existente entre operações. V5 acrescenta concessões
owned de bytes e um único proprietário de bytes retomável,
transferido após preflight e devolvido em toda saída normal,
inclusive erro/fuel/falha de alocação. Outros owners são liberados.
O descritor anterior é preservado se o preflight falhar; operações
já realizadas não são revertidas. MOVE_BYTES(24) valida intervalos
completos, permissão e fuel antes de escrever; sobreposição na mesma
concessão tem semântica memmove. V1–V4 preservadas. O host assembly
fornece apenas mecanismo genérico, sem lógica de compilador.

Ação 135 (38 instruções) assume reserva/crescimento e inserção/
anexação em buffers de saída, tanto privados quanto emprestados.
Selagem e fragmentos usam o mesmo plano. Ação 136 (49 instruções)
assume alocação, materialização e terminação do arena de strings
CIR e valida spans/ordinais; removido o laço C de cj_parse e a
alocação/cópia inicial de strings em layout_process_cir.
A propriedade do output público e a ABI portátil são preservadas.
C ainda vincula os descritores a ponteiros e as operações de efeitos;
não se considera removido nenhum import.

Stage1 reconstruído do M9 real; 1.102 comparações funcionais,
1.785 combinações de movimentos sobrepostos, oráculos de retomada,
limites/fuel, falhas, arena e edição de saídas. Runtime, composição,
M4/M9, falhas de alocação e tokens raw aprovados. graph.ailig
895.553 bytes; limite 1 MiB preservado. Sem benchmarks.

Ordem de fechamento (não avançar M11 antes do M10):
- layout_freestanding_source: completar extração M4/projection,
  construção e travessia de descritores indexados, substituir a
  coordenação de serialização/emissão por planos de saída V5.
- layout_process_cir: usar índices de nós/strings no lugar de
  vistas/ponteiros C para verificação, resolução e emissão;
  integrar mesmos descritores e planos freestanding.
- layout_validate_tokens: eliminar vistas de ponteiro e ownership
  C de escopos/assinaturas, usar agendas indexadas e emissão
  autônoma, incluindo a revalidação do CIR resultante.
Cada import só é fechado por ligação real sem scopes.c.
Gate integral e reprodução independente pendentes.
Evidência: bootstrap/native-output-v5.txt.

## M10 — extração de projeções e agenda M4 (2026-12-28)

Ações 137 (121 instruções) e 138 (185): leitura da assinatura de
registros e materialização do módulo, parâmetros, campos, tipos,
identificadores e argumentos record.make diretamente no descritor
privado, com duas concessões delimitadas e índice de linhas. Até oito
campos por lado, terminadores e capacidades explícitos; re-encoding
canônico permanece obrigatório. O caminho nativo não usa r_parse,
scan_fields nem o laço C para extrair projeções.

Ação 139 (156): parâmetros, tags e largura do bloco de entrada M4
gravados diretamente no descritor. Ação 140 (41): agenda in-place
das linhas M4, fixa os índices de operações e a contagem antes da
materialização; sem contador/parser C após entry. Retornos M4 e
borrowed usam o materializador de campos delimitados, sem varargs.
Preservado o caminho C portátil; o adaptador nativo ainda vincula
regiões, tipos de buffer, efeitos e emissão.

graph.ailig: 989.623 bytes de 1.048.576 (58.953 disponíveis).
Próxima frente estrutural: particionar ou compactar os seletores
gerados antes de ultrapassar o contrato; manter o manifesto M9 e
o gate de reprodução. Depois, completar a coordenação de descritores
e efeitos/serialização, incluindo as rotas CIR, sem esconder imports
atrás de wrappers. Auditoria de ligação ainda exige
layout_freestanding_source, layout_process_cir, layout_validate_tokens.
Nenhuma das três dependências está encerrada. Sem benchmarks.
Evidência: bootstrap/native-source-projection.txt.

## M10 — compactação comprovada e descritores diretos (2026-12-28)

Resolvido o próximo limite estrutural do gerador: compartilhar duas
continuações terminais por chunk de seletores, preservando o mesmo
conjunto de palavras de instrução, destinos distintos e PC inválido
igual a zero. O graph.ailig caiu de 989.623 para 846.754 bytes só
com a compactação. Comparação exaustiva do executável AILIG de M9
antes/depois: 58 seletores, 4.570 palavras e 232 PCs de fronteira,
todos idênticos (audit_selector_compaction.py).

Novos planos:
- 141 (33 instruções): seleção de filho CIR por índice/spans
  sobre nós packed, sem laço C em m4_item.
- 142 (81): leitura delimitada dos metadados de buffer M4,
  largura de byte e comprimento 1..2^31-1 diretamente no descritor,
  sem política decimal/composição intermediária C.
- 143 (120): layout completo de entrada e saída de registros sobre
  a concessão do descritor, valida nomes e ordenação, resolve valores,
  rejeita duplicidade, largura incompatível e campo inexistente,
  calcula offsets, índices, tamanho e alinhamento. Retiradas as
  tabelas metadata/offsets e os laços C do caminho nativo de layout.
- 144 (19): valida identificadores gerais/locais através de byte grant;
  cj_before usa o plano 67 existente, sem laço C de comparação.

Com novas capacidades, graph.ailig = 887.344 bytes, 161.232 livres
sob o limite de 1 MiB. O perfil portátil permanece como referência.
Resolver em seguida as etapas restantes de materialização CIR e
serialização/efeitos freestanding, depois escopos/assinaturas.
Não declarar remoção por wrappers: a ligação ainda exige exatamente
layout_freestanding_source, layout_process_cir, layout_validate_tokens.
Gate integral e reprodução independente pendentes, sem benchmarks.
Evidência: bootstrap/native-compact-descriptors.txt.

## M10 — serialização nativa e materialização CIR de registros (2026-12-28)

Ações 145 (61 instruções), 146 (26), 148 (45), 149 (18):
o caminho nativo de formatação não interpreta mais templates byte a
byte nem converte números por laços C. AILIG materializa os bancos
471/511/727 (147 é o binding escalar), produz a agenda de fragmentos
delimitados, renderiza números unsigned em base 10/16, e decide e
executa a cópia recortada através de MOVE_BYTES V5. A mesma agenda
é reusada na medição/emissão. C ainda vincula argumentos va_list,
strings e destino, itera os pedidos e termina o buffer; não confundir
essa camada de efeitos restante com serialização plenamente autônoma.
O formato portátil de referência e o contrato de comprimento,
truncamento e terminador são preservados.

Ações 150 (96) e 151 (156): materializam nomes/tipos dos campos e
ids/argumentos de record.get/record.make diretamente dos nós packed
CIR e arena de strings para projeção. O plano exige a forma canônica
de nós e limita contagens, spans, larguras e sufixo ":value"; a
re-serialização integral continua obrigatória para conferir chaves,
discriminantes e hashes. Retirados os laços C de materialização
dessas listas e scan_fields do percurso nativo de registros CIR.
C ainda seleciona o descritor de função e os nós-raiz.

graph.ailig: 951.414 bytes (97.162 livres sob 1 MiB).
Próxima frente: materialização indexada dos demais descritores CIR e
argumentos de emissão, substituindo o binding va_list por um contrato
de fragmentos/argumentos delimitados. O word machine atual admite
oito grants e MOVE_BYTES usa ids imediatos; estudar extensão de
concessões indexadas ou um arena de argumentos sem ponteiros.
A auditoria de ligação permanece com os três imports C:
layout_freestanding_source, layout_process_cir, layout_validate_tokens.
Nenhum import declarado fechado; gate integral e reprodução
independente pendentes. Sem benchmarks.
Evidência: bootstrap/native-format-record-cir.txt.

## Arena indexada de argumentos e montagem AILIG (28/12/2026)

Ações 152 (23 instruções) e 153 (76): o plano 152 calcula offsets
e tamanho total de uma arena byte a partir dos comprimentos autorizados,
com limite de 128 MiB. O plano 153 percorre a agenda de 145, associa
os argumentos pelos pares offset/comprimento, confere todos os spans
mesmo quando a saída é truncada, processa escapes, comprimento lógico,
MOVE_BYTES e NUL final em uma execução V5. Usa seis grants; não exige
aumentar a ABI nem exportar ponteiros. O adaptador C consome va_list
uma única vez, vincula os valores do ABI e copia os argumentos para a
arena (1 KiB inline, região temporária maior se necessário). Emissão
dinâmica mede e escreve com a mesma arena; não repete conversões numéricas
nem chama uma máquina por fragmento. O percurso portátil permanece intacto.

Limite/decisão: arena implica uma cópia adicional dos argumentos e
mantém o binding va_list e a reserva externa C; ainda não é autonomia
do emissor. O limite interno da arena é superior ao documento CIR
de 64 MiB. O efeito em desempenho não foi medido.

Stage1 reconstruído do M9 real; 68 seletores anteriores e 5.497 PCs
idênticos, 1.102 comparações diferenciais, oráculos diretos, runtime,
composição, M4/M9, ownership e tokens raw passaram. O teste do adaptador
cobre arena inline/temporária, truncamento, capacidade zero e falha
do provedor sem vazamento. Graph 967.466 bytes (81.110 livres).
Evidência: bootstrap/native-format-argument-arena.txt.

Próxima frente: representar argumentos na origem como descritores
tipados (eliminar va_list), integrar reserva/append ao dono V5 e
materializar demais descritores CIR; depois substituir a orquestração
de análise, emissão e validação. Permanecem os três imports C
layout_freestanding_source, layout_process_cir, layout_validate_tokens;
a ligação sem scopes.c ainda falha. Gate integral e reprodução
independente pendentes; sem benchmarks.

## Descritores tipados e append de saída V5 (28/12/2026)

Ação 155 (48 instruções) valida a sequência de tags dos argumentos,
consumindo exatamente o contrato da agenda 145 (inclusive os dois
argumentos de %.*s). Produz triplas de efeito com índice do valor e
índice de precisão ou sentinela. Nenhum ponteiro entra na máquina.
Os emissores nativos escalar, freestanding e AMD64, e renderizações
fixas, agora vinculam descritores tipados via C11 _Generic e
compound literals, sem va_list na emissão nativa. O adaptador
verifica índices antes de aplicar efeitos de leitura/cópia; o
percurso portátil e a varargs do scanner de entrada permanecem.
A fachada de macros admite até 23 argumentos explícitos (mais
sentinela); não altera a linguagem AILIG nem sua ABI pública.

Ação 154 (89 instruções) valida a agenda e todos os spans em uma
primeira passagem, calcula o comprimento final, aplica a política
215/23 de crescimento ao dono V5 ou grant fixo e escreve na segunda
passagem dentro da mesma execução. Preserva prefixo e NUL, rejeita
insuficiência de grant emprestado/malformed antes de escrever, e
reflete o dono inclusive no erro do provedor. Retiradas chamadas
C separadas de medida, reserva e escrita na emissão dinâmica.
Não muda a ABI V5, não encobre os imports. A cópia de argumentos
para a arena e a coordenação superior continuam em C.

Stage1 M9 real; 70 seletores/5.604 PCs anteriores idênticos,
1.102 comparações diferenciais, oráculos de tags, dono retomável,
grant insuficiente, falha e efeitos, runtime, composição, M4/M9,
ownership e tokens raw passaram. Graph 989.289 bytes (59.287 livres).
Evidência: bootstrap/native-format-typed-append.txt.
Sem benchmarks; gate integral e reprodução independente pendentes.

Próxima frente: materializar os descritores restantes de CIR e
orquestrar análise/validação/emissão por efeitos tipados AILIG.
Preparar uma partição do graph caso o limite de 1 MiB impeça
novas migrações; não substituir o host C por um wrapper.
A ligação sem scopes.c ainda exige layout_freestanding_source,
layout_process_cir e layout_validate_tokens.

## Materialização vetorial de descritores CIR (28/12/2026)

Ação 156 (58 instruções): projeta um campo de texto de cada elemento
de array plano canônico, com span do elemento, posição do campo,
largura/limite de linhas e grants explícitos de nós, arena de strings
e destino. Confere contagem, spans, tamanho do destino, scalar e
comprimento/NUL. Reutilizada para parâmetros M4, nomes e hashes de
portas borrowed, operandos nomeados M4/borrowed e fontes das arestas
CFG. Retirados os laços C de extração campo a campo dessas listas.
A re-serialização completa continua obrigatória para conferir chaves,
discriminantes e demais campos não projetados.

Ação 157 (61 instruções): materializa literal escalar ou array de
literais diretamente dos bytes e offsets de nós, com saída u64
delimitada e regras 47/49 (159/98 são bindings). Elimina os laços
C de interpretação de dígitos e da lista de literais M4. Ação 158
(36 instruções): compara o hash de tipo de 64 bytes com os três
grants de hashes escalares registrados, incluindo ausência de
descritor. Retira o cursor C de comparação. Referência portátil
preservada; sem ampliação da ABI V5.

Stage1 M9 real, 72 seletores anteriores/5.749 PCs idênticos,
1.102 comparações diferenciais, oráculos de span/limite, literais
u32/u64/bool/overflow e hash, runtime, composição, M4/M9, ownership
e tokens raw aprovados. Evidência: bootstrap/native-cir-array-projection.txt.
O graph monolítico tinha 1.014.605 bytes, apenas 33.971 livres sob 1 MiB.

### M10 — partição estrutural dos seletores (28/12/2026)

Partição concluída em graph (127.720 bytes), graphplans (425.116) e
layoutplans (460.567). O maior módulo tem 588.009 bytes livres; o
limite de 1 MiB permanece. O registro explícito preserva os 75 IDs e
5.616 words gerados; auditoria comparou 5.916 PCs (incluindo fronteiras)
e 435 rotas de núcleo, lacunas, IDs altos e partições disjuntas.
O símbolo ailig_graph_main continua com o mesmo ABI, roteado por uma
tabela estática de bytes e tail jumps; o núcleo exporta ailig_graph_core.
O dispatcher é Assembly gerado, sem introduzir lógica C nem alterar o
contrato da VM. O registrador de módulos, o pin M9, a seed de desenvolvimento
e o rebuild já incluem os oito componentes. Seed M9 e seed de desenvolvimento
produziram objetos idênticos; o primeiro stage2 reproduziu o ELF stage1.
Evidência: bootstrap/native-selector-partition.txt.

### M10 — projeção estrutural do CIR escalar (28/12/2026)

A ação 160 (cirschemaprojectionplan) materializa os índices relativos
dos campos de uma subárvore em um vetor limitado, em uma única passagem
sobre os pares chave/valor. Compara o esquema exato contra o banco de
chaves, valida contagem, spans, limites e encerramento. O consumidor
só usa o vetor se a execução for concluída com sucesso. O caminho
portátil mantém o percurso independente de referência.

Validação escalar usa a projeção nos 17 esquemas: descritor e primitivo,
assinatura, portas/referências/literal, operação/chamada, terminadores,
interface/função/bloco/corpo/módulo vinculado. Identidade usa campos
projetados; validação e lowering AMD64 compartilham os descritores de
operações e terminadores. A seleção do esquema e os vínculos de
grants/serviços ainda ocorrem no adaptador C; não se trata de fechar
layout_process_cir. Layoutplans: 469.366 bytes, 579.210 livres.

Projeção validada em 1.156 cruzamentos de esquemas por modo;
75 seletores anteriores/5.916 PCs e 440 rotas preservados. O leitor
nativo da etapa anterior compilou o shard alterado, com CIR/objeto
idênticos ao caminho de desenvolvimento; o leitor novo reproduziu
CIR/ASM do shard. Runtime, composição, M4 e M9 passaram. O pin esperado é derivado
dessas saídas concordantes; a preparação fresca a partir do ZIP M9
exato não foi repetida porque o arquivo local disponível tem outro
digest. O gate integral continua pendente.
Evidência: bootstrap/native-cir-schema-projection.txt.

### M10 — classificação de nomes e assinaturas escalares (28/12/2026)

Três novos planos AILIG (161–163) materializam o mnemônico em quatro
words (três componentes e assinatura), classificam operação/terminador,
primitivo, rótulo ABI e referência, e validam/materializam arrays de
parâmetros primitivos diretamente no registro de 112 bytes. O plano
de assinatura usa a subárvore imutável, os bytes JSON canônicos e
máscara de tipos registrados; os campos de nome/length são zerados e
o vetor só é utilizado após sucesso. A classificação semântica
continua usando as regras AILIG existentes; C vincula efeitos e grants.
O banco de esquemas 791 também usa a expansão AILIG 146, eliminando
o laço de bytes C correspondente.

76 seletores anteriores/5.974 PCs e 443 rotas preservados. 3.392
descritores/receitas de mnemônicos, 256 casos de assinatura e 1.156
cruzamentos de esquemas aprovados em cada modo. 130 comparações CLI,
32 rejeições semânticas re-seladas e 640 mutações CIR diferenciais.
Runtime, composição, M4 e M9 aprovados. Layoutplans: 505.785 bytes,
542.791 livres. Objeto/ELF de desenvolvimento e nativo idênticos;
o novo leitor reproduziu CIR/ASM do shard. Evidência:
bootstrap/native-cir-mnemonic-signatures.txt.

Correção do impedimento anterior: o ZIP externo era um contêiner do
artefato, e não o pacote Linux propriamente dito. Seu ZIP interno
corresponde exatamente ao digest a05e6f03120328b1a7595fcf3bff577662966e3a4b8a4b5e8173137072c0b439.
A preparação fresca M9 passou e todos os hashes esperados foram
confirmados. ELF/objeto stage1 M9 idênticos aos caminhos nativo/dev;
oito módulos aceitos, ciclo rejeitado. O gate completo de dois
runs/stages ainda precisa terminar.

### M10 — portas nomeadas, escopos e referências (29/12/2026)

Seletores 164–166 em layoutplans: projeção de portas nomeadas diretamente
dos offsets e bytes CIR canônicos para registros de 112 bytes, com
identificador, ordem estrita, catálogo de hashes e extensão verificados;
materialização de slots densos a partir dos registros validados (tipo
semântico ou offset AMD64); resolução exata de referências em dois
escopos, com precedência local e fallback de parâmetro. O índice de
hash reutiliza a ação 29. O validador consome os registros publicados,
sem reler cada porta; a emissão AMD64 usa a mesma projeção e vinculação.
O C ainda fornece regiões, grants e coordenação de recursos; mantém-se
o caminho portátil independente. O grant vazio V5 deve ter largura 1.

96 casos de catálogo/ordem/extensão e 284 consultas por modo aprovados;
79 seletores anteriores/6.216 PCs e 446 rotas preservados. Runtime,
composição, M4/M9, 130 comparações CLI, 32 rejeições re-seladas
e 640 mutações CIR diferenciais aprovados. Layoutplans: 556.673 bytes, 491.903 livres. A preparação
M9 com o ZIP interno fixado e stage1 passou, objeto e ELF idênticos
ao desenvolvimento; o gate completo de dois runs não está concluído.
Evidência: bootstrap/native-cir-named-ports.txt.

### M10 — argumentos de chamadas/arestas e assinaturas de entrada (29/12/2026)

Ações 167–168: a primeira valida diretamente os bytes do array CIR
canônico, a numeração decimal exata de portas de chamada, o catálogo
de hashes e os tipos esperados, resolvendo as referências nos dois
escopos com precedência local. O host publica a aresta somente após
aprovação. A mesma ação, após validação semântica completa, materializa
pares tipados (slot de origem, destino AMD64) para chamadas e arestas;
a sequência de destinos usa as regras 743 e 759. A segunda ação compara
as fatias de parâmetros da assinatura da função e do bloco de entrada.
O C fornece grants, capacidade, publicação e despacho de emissão; o
caminho portátil continua como oráculo separado. Nenhuma nova ABI.

26 casos diferenciais de argumentos/assinaturas por modo, incluindo
128 argumentos, portas não canônicas, precedência local, catálogo e
tipos incompatíveis; quatro schedules de emissão vazios/128 argumentos
com guarda de saída. Chamada real de oito argumentos e desvio:
ASM idêntico ao leitor anterior; injeções de falha de alocação incluídas.
82 seletores anteriores/6.553 PCs e 448 rotas preservados. Runtime,
composição, M4/M9, 130 comparações CLI, 32 rejeições re-seladas e
640 mutações CIR diferenciais passaram.
Layoutplans: 608.156 bytes, 440.420 livres. M9 fixado: stage1 byte a byte
idêntico ao dev, oito módulos aceitos e ciclo rejeitado; gate integral
de dois runs ainda pendente. Evidência: bootstrap/native-cir-arguments.txt.

### M10 — índices coletivos, frames e exportações (29/12/2026)

Ações 169–171: 169 projeta arrays homogêneos de objetos CIR em linhas
densas de offsets com esquema exato, extensão, ordem estrita e
identificadores opcionais verificados. Catálogo de tipos, declarações
de funções, corpos e blocos consomem as linhas; validação e AMD64
reutilizam os campos projetados. 170 materializa slots de nomes dos
blocos e bases cumulativas do frame; o host publica o índice de hash
existente após sucesso. 171 valida o cursor de seleção das exportações
e consumo integral da lista de entradas, preservando a regra anterior
que admite exportação declarada mas não selecionada. C mantém digest,
publicação de registros, recursos e despacho dos efeitos.

9 casos de esquema/ordem, 2 schedules de frame e 8 schedules de
exportação por modo; 84 seletores/6.893 PCs e 451 rotas preservados.
130 comparações CLI, 32 rejeições re-seladas, 640 mutações CIR,
runtime, composição, M4/M9 e falhas de alocação passaram.
Layoutplans 650.985 bytes, 397.591 livres. M9 fixado e stage1
idêntico ao dev, oito módulos aceitos e ciclo rejeitado.
Evidência: bootstrap/native-cir-collective-indexes.txt.

Impedimento operacional resolvido: a execução longa anterior chegou
ao stage3 enquanto a árvore era editada, produzindo um shard
diferente do pin da revisão anterior. Não é prova de divergência
em fontes idênticas. from_m9.sh/rebuild.sh agora copiam o fechamento
dos fontes em diretório isolado, confirmam o manifesto SHA-256
antes/depois da cópia e executam ali. Teste de isolamento passou;
o novo gate isolado fez stage1 idêntico. Dois runs completos pendentes.

## M10 — receitas coletivas de operações e terminadores (29/12/2026)

A ação 172 projeta coletivamente arrays mistos de operações e
terminadores CIR em linhas de offsets relativos com esquema exato;
173 verifica campos, identificadores, vazio de efeitos, tipo de
resultado e coerência do esquema com a receita, produzindo receitas
semântica e AMD64 e tag de resultado. Validação e emissão usam esse
mesmo pipeline; o caminho C portátil permanece oráculo independente.
Os efeitos semânticos são executados na ordem original.
17 casos diretos por modo, 87 seletores/7.179 PCs e 453 rotas
preservados; 130 comparações CLI e 32 rejeições re-seladas,
runtime, composição, M4/M9 e falhas de alocação passaram.
Layoutplans 719.182 bytes, 329.394 livres. M9 fixado, stage1
isolado idêntico ao dev; oito módulos aceitos e ciclo rejeitado.
Evidência: bootstrap/native-cir-collective-recipes.txt.

## M10 — efeitos escalares retomáveis e escopos locais (29/12/2026)

174 constrói diretamente em AILIG um índice privado dos nomes locais
com sentinela UNBOUND, detecção de duplicatas, limite de nomes e colisão
da referência param:value. 175 controla cursor, receita, pedido e
resposta tipados e publicação de tipo em ordem; uma referência futura
ou à própria operação não pode resolver antes da validação. Não há
callback de ponteiro bruto. 176 valida os operandos nomeados e referências
de retorno/desvio com hashes e resolução nos escopos; 177 valida o
literal, porta, hash de tipo, sufixo do mnemonic e faixa numérica.
O C portátil continua como caminho independente. O host ainda oferece
alocação, encaminhamento da chamada/aresta, publicação CSR e coordenação
de nível superior; não houve eliminação de import.

9 casos de índices/continuação e 33 de efeitos escalares; 37 rejeições
re-seladas (incluindo antecipação, autorreferência e duplicatas), 130
comparações CLI, 640 mutações CIR diferenciais, runtime, composição,
M4/M9 e falhas de alocação passaram.
89 seletores/7.632 PCs e 457 rotas preservados. Layoutplans 820.690 bytes,
227.886 livres. M9 fixado; stage1 isolado aceitou oito módulos e rejeitou
o ciclo; CIR de lexeme idêntico ao pin. No gate anterior (172–173),
stage2 e stage3 do primeiro run já produziram ELF idêntico ao stage1.
Evidência: bootstrap/native-cir-scalar-effects.txt.

## M10 — destinos, CSR e reutilização do grafo AMD64 (29/12/2026)

178 resolve o destino CIR uma única vez e valida ID, aridade, resultado
e limites da assinatura; a entrada de corpo e as arestas usam índices
numéricos. 179 valida lotes de arestas, amplia a arena de bytes adotada
via V5, preenche linhas CSR e publica cursor/contagem só após sucesso.
180 aloca e publica o vetor exato de offsets por grant V3. A implementação
serve tanto aos grafos do fonte quanto do CIR. O C fornece o provedor
de memória e a vida útil dos donos, não o algoritmo de crescimento.
181 reutiliza os destinos de chamadas do CSR sem nova busca por nome
e materializa coletivamente offsets de símbolos locais AMD64, sem
scope_put individual. O caminho C portátil independente foi preservado.

519 casos de destino/assinatura, 51 etapas CSR, 8 schedules AMD64 e
4 casos de falha/retry em cada modo. 93 seletores/8.305 PCs e 461 rotas
preservados; 130 CLI, 37 rejeições re-seladas, 640 mutações CIR,
runtime, composição, M4/M9 e injeção de falhas passaram. Layoutplans 856.674 bytes, 191.902
livres. M9 fixado, stage1 isolado aceitou oito módulos e rejeitou ciclo;
CIR/ASM de lexeme idênticos ao pin. Comparação independente local
confirmou os artefatos dos quatro stages 2/3 de 172–173 idênticos ao
stage1/pin e os dois stages do run1 de 174–177 também idênticos;
o gate integral da revisão atual permanece em andamento. Evidência:
bootstrap/native-cir-csr-publication.txt.

Próxima frente: registro de declarações/assinaturas e seus donos
de arenas, reaproveitamento dos índices CFG de blocos na emissão,
e a coordenação superior dos corpos e rotas freestanding. A ligação
sem scopes.c continua exigindo layout_freestanding_source,
layout_process_cir e layout_validate_tokens; nenhum import fechado.
Gate isolado integral de dois runs e reprodução independente por
terceiros pendentes. Sem benchmarks.

## M10 — arenas de declarações e CFG verificado na emissão (29/12/2026)

182 valida previamente os registros de parâmetros, calcula o novo
limite lógico, amplia a arena adotada via V5 e copia bytes em lote.
Uma fatia emprestada da própria arena é representada por índice,
não por ponteiro mantido durante o resize. 183 usa a arena adotada
de assinaturas para crescer, empacotar a faixa e escrever a nova
linha de 16 bytes. O C publica a inserção no índice de nomes e a
contagem de parâmetros somente depois das duas etapas; falhas
permitem retry preservando o prefixo publicado. A API portátil C
permanece independente.

184 calcula coletivamente as bases de frame AMD64 a partir das
linhas verificadas, sem materializar um segundo índice de nomes.
185 verifica a cardinalidade do terminador e extrai os IDs dos
destinos do CSR validado, sem lookup textual. A emissão conserva
somente os offsets, dono das arestas e ID de entrada de cada corpo
até o fim; validação sem emissão não conserva os CFGs. A troca
evita reconstrução mas aumenta a duração de vida dos grafos
compactos durante emissão; não há medição de desempenho.

257 inserções, 257 consultas, 257 duplicatas, 44 cópias internas
com crescimento, 3 rejeições, 4 falhas/retry em cada modo, 2
schedules de frame e 10 casos CFG. 130 comparações CLI idênticas,
37 rejeições re-seladas e 640 mutações CIR; runtime, composição,
M4/M9 passaram. 97 seletores/8.544 PCs preservados e 465 rotas de dispatch.
Stage1 isolado aceita oito módulos e rejeita um ciclo.
Layoutplans 887.395 bytes, 161.181 livres. Evidência:
bootstrap/native-declaration-arenas-cfg.txt.

Próxima frente: levar a coordenação de publicação de múltiplos
donos e os efeitos superiores de corpos e rotas freestanding
para AILIG. V5 adota apenas um dono por execução; o commit lógico
entre arenas e índice ainda é coordenado pelo C. Avaliar
continuações com grants e estados explícitos, ou contrato de
múltiplos donos se indispensável, sem esconder C em wrappers.
Persistem layout_freestanding_source, layout_process_cir e
layout_validate_tokens, confirmados pela tentativa de ligação
sem scopes.c. Gate isolado integral de dois runs e reprodução
independente por terceiros pendentes. Sem benchmarks.

## M10 — múltiplos donos V6 e publicação integral de registros (29/12/2026)

Superada a limitação de adoção de um único dono por execução: V6
estende o runtime experimental AMD64, sem novos opcodes. Adota até
oito donos de bytes explicitamente autorizados, com máscaras e
descritores por slot. Antes de alterar qualquer dono, verifica todas
as extensões, empréstimos, sobreposições e estruturas de controle.
Devolve todos os donos selecionados em HALT, falta de fuel, entrada
inválida ou falha de alocação; não promete rollback de byte/resize.
PUBLISH de V3/V5 permanece separado; V6 usa HALT.

186 encadeia as etapas de parâmetros e assinaturas em uma execução.
187 realiza a alocação das novas tabelas densas e buckets, cópia,
inserção e rehash coletivo, mantendo as antigas até confirmação.
188 integra as quatro arenas com V6, calcula faixa e nome, prepara
o índice de destino e devolve o efeito final: trocar as duas tabelas
novas, ou publicar um bucket quando já existe capacidade. Falha
preserva o prefixo lógico visível e permite retry. C mantém o
adaptador de grants, verificação inicial via seletor de lookup e
commit/lifetime dos ponteiros; sem nova busca, alocação ou decisão
semântica entre os estágios de publicação. O C portátil permanece
independente. O crescimento do índice pode manter duas tabelas
temporariamente vivas; não medimos impacto de memória/desempenho.

Testes V6: 12 rejeições de preflight, falha da segunda alocação,
fuel, publicação inválida, release e dois traps de provedor
sobrepondo outros donos/descritores. 257 inserções/consultas/
duplicatas, 44 cópias internas, 4 falhas/retry de declaração em
cada modo, runtime, composição e M4/M9 passaram. 130 comparações
CLI, 37 rejeições re-seladas e 640 mutações CIR passaram.
101 seletores e 8.747 PCs
preservados; 468 rotas. Layoutplans 954.994 bytes, 93.582 livres.
Stage1 isolado aceitou oito módulos e rejeitou ciclo. Evidência:
bootstrap/native-v6-declaration-publication.txt.

Próxima frente: migrar a coordenação superior de corpos, ciclo de
vida dos layouts e dos documentos CIR e rotas freestanding para
planos AILIG. O limite V5 não impede mais essa frente, mas não
equivale a autonomia do compilador. Antecipar nova partição de
seletores antes do limite de 1 MiB. A tentativa de ligação sem
scopes.c ainda exige layout_freestanding_source, layout_process_cir,
layout_validate_tokens. Gate integral de dois runs e reprodução
independente por terceiros pendentes. Sem benchmarks.


## M10 — partição de controle e coordenação superior (2026-12-29)

A terceira partição `bootstrap/controlplans.ailig` recebe os seletores
160–190; `graphplans` (425.116 bytes), `layoutplans` (460.567 bytes)
e `controlplans` (507.601 bytes) ficam abaixo de 1 MiB.
O dispatch, catálogo de exports (15), preparação M9 e reprodução a
nove módulos acompanham a partição. Todos os 104 seletores anteriores
mantêm as 9.194 palavras/PCs auditados e 470 casos de roteamento passam.

O plano 189 publica por V3 a sequência completa de efeitos de corpo
(declarar portas, validar assinatura de entrada, validar blocos, fechar
grafo) e de módulo ligado (validar corpos, fechar grafo). O plano 190
controla a progressão token → decode → módulo → CIR → revalidação,
incluindo mapeamento de falhas e descarte antes da publicação. C executa os
efeitos tipados e conserva as responsabilidades de aquisição/liberação
dos donos; a implementação portátil continua independente. A lista
de controle possui custo de memória adicional proporcional ao número
de linhas; não há avaliação de desempenho nesta fase.

258 oráculos de cronograma e 84 transições, preflight/rejeição/falha
de alocação, M4/M9, testes de composição e de propriedade passaram.
Stage1 isolado validou nove módulos e rejeitou um ciclo. Evidência:
`bootstrap/native-upper-control.txt`.

Próximo: continuar o ciclo de vida de layout/documento CIR, reutilizar
projeções e índices já validados na emissão, migrar as rotas
freestanding e materializar efeitos ainda em C. Continuam os três
imports de host: `layout_freestanding_source`, `layout_process_cir`,
`layout_validate_tokens`. Não declarar autonomia até ligação sem
scopes.c, gate integral reproduzido e reprodução independente por
terceiros. Sem benchmarks; otimização sistemática após a migração.


## M10 — ciclo de vida dos documentos e reutilização verificada (2026-12-29)

Os seletores 191–194 transferem quatro responsabilidades adicionais:
191 controla parse/roteamento/validação/emissão de documento CIR, com
status terminal exato; 192 controla a execução freestanding, igualdade
canônica e autorização de publicação; 193 percorre descritores de tipos
de memória diretamente nos nós imutáveis, resolvendo o hash em u64,
bool ou ref; 194 seleciona o caminho borrowed de CIR, inclusive pela
sequência de operações. O C vincula grants, executa efeitos tipados e
garante liberação em todas as saídas. A referência portátil permanece
independente; hashes de tipo na rota nativa precisam de 64 caracteres.

Na emissão escalar, o documento entrega os índices de corpos/blocos,
projeções de interface, donos de assinaturas/parâmetros e receitas
de operações/terminadores produzidos pela validação. Não há nova
projeção 164/169/172/173; a instrumentação funcional confirma contagens
iguais nas duas rotas. As receitas são privadas e mutáveis somente na
redução AMD64; cada conjunto é liberado ao fim da emissão do corpo,
e os conjuntos restantes em qualquer falha. Validação sem emissão
não retém esses donos. A retenção pode aumentar memória de pico;
não foi realizado benchmark de tempo ou memória.

A partição controlplans usa 589.336 bytes, abaixo de 1 MiB. A auditoria
preservou 106 seletores e 9.280 PCs; 474 casos de roteamento passaram.
756 transições de documentos, oito programas freestanding, 320
combinações de metadados em cada implementação e testes de falha de
alocação passaram. Stage1 isolado validou nove módulos e rejeitou ciclo.
Evidência: `bootstrap/native-document-lifecycle.txt`.

Próxima frente: migrar o conteúdo dos efeitos de decode/extract/check
e materialização dos perfis freestanding (borrowed_decode, m4_decode,
r_decode e equivalentes de fonte), e ciclo de vida/efeitos de layout
escalar; consolidar donos e publicação sem esconder C em wrappers.
Continuam `layout_freestanding_source`, `layout_process_cir` e
`layout_validate_tokens` na ligação sem scopes.c. Não há fechamento
do M10, gate integral da revisão nem reprodução independente de terceiros.

## M10 — projeção nativa de operações, assinaturas e terminadores

Seis seletores AILIG passam a materializar diretamente operações (195),
busca de função e tipo de retorno (196–197), catálogo de tipos (198),
layout da assinatura (200) e terminadores (201). A travessia imutável
desses descritores deixa o caminho C nativo; o adaptador ainda concede
regiões, liga efeitos numéricos e publica os resultados após sucesso.
A referência portátil permanece independente. A quarta partição,
`bootstrap/decodeplans.ailig` (398.227 bytes), separa o novo conteúdo sem
alterar os 110 seletores anteriores. O gerador agora rejeita rótulos
duplicados (corrigido um salto de projeção de terminador).

Stage1 isolado: dez módulos válidos e um ciclo rejeitado; M4/M9 com CIR
e assembly idênticos; 27 novos oráculos de decodificação, 130 comparações
CLI, 37 rejeições semânticas reassinadas, 640 CIR malformados,
composição, falhas de alocação e roteamento de seletores passaram.
Evidência: `bootstrap/native-memory-decode.txt`. Sem benchmarks.

Continuam as três importações diretas do host C:
`layout_freestanding_source`, `layout_process_cir` e
`layout_validate_tokens`. Próxima frente: materializar corpos/blocos
e respectivas capacidades/efeitos, avançar sobre extração de fonte,
semântica/emissão e ciclo de vida de layout escalar. Não substituir
implementações C por meros wrappers. O gate integral desta revisão e a
reprodução independente por terceiros seguem requisitos de fechamento.

## M10 — hierarquia freestanding e terminadores de fonte

Seletores 202–203 geram linhas privadas de efeitos de 96 bytes para
todo o vetor de corpos ou blocos: nome, offsets relativos dos filhos,
aridade e quantidade de operações. Perfis escalar, borrowed e record
passam a consumir essas linhas no caminho nativo, sem percorrer objetos
JSON no laço C; o host ainda vincula os grants, aloca os blocos e aplica
efeitos. O seletor 204 materializa diretamente da linha-fonte canônica
return/jump/branch, incluindo condição, destinos e argumentos. O
adaptador genérico scan_fields mantém seus oráculos, mas não é mais
chamado pelo fluxo nativo de produção. A referência portátil continua
independente. Inicialização de vetores privados usa a operação de
memória do próprio host, evitando uma importação implícita de libc.

Decodeplans agora tem 600.533 bytes; 116 seletores anteriores preservados
(12.449 PCs/487 rotas). Stage1 isolado: dez módulos aceitos e ciclo
rejeitado. M4/M9 mantiveram CIR e assembly idênticos. 17 novos oráculos
cobrem hierarquia e terminadores da fonte. Runtime, composição, falhas
de alocação e arena passaram; corrigidas declarações/grants do teste
isolado de arena, com oráculos de banco e delimitadores. Evidência:
`bootstrap/native-memory-hierarchy.txt`. Sem benchmarks.

Próxima frente: substituir a montagem de metadados semânticos de
borrowed_type_block, os efeitos de materialização/emissão e o ciclo de
vida de layout escalar, realizando a migração do conteúdo dos efeitos,
não apenas da interface. Continuam os três imports diretos:
`layout_freestanding_source`, `layout_process_cir`,
`layout_validate_tokens`. Gate integral e reprodução independente
permanecem requisitos de fechamento do M10.

## M10 — resolução semântica coletiva e metadados de empréstimo

Seletores 205–209: resolução de identidade e operandos SSA por bloco
inteiro (inclusive escalares e bytes), classificação de operações
borrowed, resolução de assinaturas/chamadas, montagem de metadados
semânticos, publicação de ordinais de alocação, preparação dos efeitos
de empréstimo e publicação de identidades de liberação. A ligação das
assinaturas de entradas não contíguas é feita uma vez por módulo.
O host C continua fornecendo regiões, donos e efeitos de alocação;
não decide os novos metadados por operação. A referência portátil
permanece independente. O seletor 205 usa pesquisa limitada por bloco;
otimização de desempenho é posterior à migração.

Decodeplans: 676.178 bytes; 119 seletores anteriores preservados,
13.783 PCs e 492 rotas. Stage1 isolado aceitou dez módulos e rejeitou
um ciclo. M4/M9 mantiveram CIR e assembly idênticos; runtime,
composição, 145 comparações CLI de memória/records, 37 rejeições
semânticas reassinadas, 640 CIR malformados e falhas de alocação
passaram. Evidência: `bootstrap/native-memory-semantic.txt`.
Sem benchmarks.

Continuam `layout_freestanding_source`, `layout_process_cir` e
`layout_validate_tokens` na ligação sem scopes.c. Próxima frente:
migrar a classificação/metadados restantes de m4_check/byte_check,
resolução de terminadores/portas e materialização/emissão, e o ciclo
de vida de layout escalar. Gate integral da revisão e reprodução
independente por terceiros continuam requisitos de fechamento do M10.

## M10 — metadados escalares/bytes e emissão direta de linhas

Seletores 210–213: classificação e metadados escalares/bytes por bloco;
projeção dos formatos canônicos de operação; escalonamento AMD64 dos
perfis de memória e borrowed diretamente sobre as linhas validadas,
sem os dois vetores transitórios de classificação. O host C concede
regiões limitadas, vincula os efeitos e fragmentos de texto; o perfil
portátil independente foi conservado. Não foram introduzidos wrappers
para substituir nominalmente as dependências diretas.

Decodeplans: 721.365 bytes (abaixo de 1 MiB). Os 124 seletores
anteriores preservaram 14.283 PCs e 496 rotas. Stage1 isolado aceitou dez
módulos e rejeitou um ciclo. M4/M9 mantiveram CIR e assembly idênticos;
145 comparações CLI, 37 rejeições semânticas reassinadas, 640 CIR
malformados, composição e os novos oráculos de projeção passaram.
Evidência: `bootstrap/native-memory-emission.txt`. Sem benchmarks.

Continuam `layout_freestanding_source`, `layout_process_cir` e
`layout_validate_tokens` na ligação sem scopes.c. Próxima frente:
resolução de terminadores/portas, montagem de argumentos de emissão e
ciclo de vida do layout escalar; substituir os efeitos de coordenação
restantes antes de retirar as três entradas. Gate integral de dois
runs e reprodução independente por terceiros continuam requisitos
de fechamento do M10.

## M10 — referências dos terminadores e argumentos AMD64

Seletores 214–217: resolução coletiva das referências SSA dos
terminadores (incluindo predicado e retorno tipados), identidade do
destino e validação das portas/loans distintos, escalonamento de saltos
diretamente das linhas validadas e argumentos de emissão escalar
embutidos no próprio pedido AMD64. A concessão de memória é calculada
e validada uma vez por operação quando necessária; não se cria um
vetor adicional de argumentos. O host vincula o resultado validado e
os efeitos de texto. O perfil portátil permanece independente.

A primeira tentativa de escrita direta da identidade do destino foi
rejeitada pela máquina por sobreposição da região da aresta com o
catálogo dos blocos. A correção conserva ambas como leitura e devolve
a identidade validada ao adaptador, sem relaxar o contrato de grants.

Decodeplans: 792.144 bytes (abaixo de 1 MiB). 128 seletores anteriores,
14.584 PCs e 500 rotas preservados/verificados. Stage1 isolado aceitou
dez módulos e rejeitou um ciclo. CIR/assembly M4/M9 permaneceram
idênticos; testes de runtime, composição, oráculos de referências,
portas e argumentos de emissão e falhas de alocação passaram.
145 comparações CLI, 37 rejeições semânticas reassinadas e 640 CIR
malformados também passaram. Evidência: `bootstrap/native-memory-terms-args.txt`. Sem benchmarks.

Continuam `layout_freestanding_source`, `layout_process_cir` e
`layout_validate_tokens` na ligação sem scopes.c; não substituímos
as dependências por wrappers. A próxima frente é a migração efetiva
do ciclo de vida do layout escalar (propriedade de tabelas, concessões
e transições de criação/publicação/revogação/liberação), além dos
efeitos materiais restantes de documentos e emissão. Gate integral
de dois runs e reprodução independente continuam requisitos de
fechamento do M10.

## M10 — ciclo de vida do layout escalar e assinaturas

Seletores 218–221: indexação, criação das linhas e projeção dos
metadados em uma execução V6, com três donos de byte explícitos;
liberação coletiva dos donos do layout (incluindo eventos); cálculo,
crescimento quando necessário e preenchimento dos eventos em uma
execução V5 com reaproveitamento do dono; reconhecimento de assinatura
e materialização exata de parâmetros em uma execução V5, com limpeza
automática do descritor privado. O host apenas vincula os offsets às
views de ponteiros e publica os registros aceitos. O caminho portátil
de cópia permanece independente. Não houve troca nominal das três
dependências por wrappers.

O plano V6 devolve inclusive donos parcialmente alocados quando o
provider falha, e o plano de liberação os consome sem publicar views
inválidas. Os testes verificam igualdade byte a byte com os planos
23/39/40, reaproveitamento da região de eventos e igualdade das
assinaturas (incluindo falhas nos providers). Nenhum ponteiro entra
nos registradores AILIG.

Decodeplans: 882.016 bytes (abaixo de 1 MiB). 132 seletores anteriores,
15.054 PCs e 504 rotas verificados. Stage1 isolado: dez módulos
aceitos, ciclo rejeitado. M4/M9 idênticos; runtime, composição,
512 oráculos de layouts, 256 de eventos, 192 de assinaturas e falhas
de alocação passaram. 165 comparações CLI, 96 mutações de fonte,
37 rejeições semânticas reassinadas e 640 CIR malformados passaram.
Evidência: `bootstrap/native-token-layout.txt`.
Sem benchmarks.

Continuam `layout_freestanding_source`, `layout_process_cir`
e `layout_validate_tokens` na ligação sem scopes.c. O restante
envolve o ciclo de vida dos registros de funções/blocos/escopos e os
efeitos materiais da validação de corpos e publicação de documentos.
O gate integral de dois runs e a reprodução independente ainda são
requisitos do fechamento do M10.

## M10 — ciclo de vida nativo de escopos e registros (2026-12-30)

Os seletores AILIG 222–224 substituem decisões materiais do host:
222 pesquisa, resolve duplicatas, solicita crescimento ou grava e publica
o símbolo no mesmo plano V5; 223 adota os dois donos de CSR em V6,
valida alvos, reserva offsets/arestas e publica os cursores;
224 reserva a lista de chamadas pendentes e escreve o alvo em V5.
O crescimento integral de símbolos continua no seletor 187.
Escopos e registros mantêm descritores explícitos; o plano 219 libera
coletivamente os donos. A transferência de CFG validado para emissão
AMD64 também transfere o dono de offsets, sem liberar a view em uso.
A rota portátil permanece independente.

A compilação isolada a partir do M9 passou. Os 136 seletores anteriores
(15.651 PCs/palavras e 507 rotas) preservam o contrato; decodeplans tem
913.530 bytes (limite de 1 MiB). Os testes diretos incluem 96 oráculos
de inserção/duplicata/capacidade e falhas/retries de CSR e chamadas.
Os testes de publicação/ownership cobrem também CIR com múltiplos
blocos, incluindo 124 falhas na saída própria e 120 na emprestada.
Runtime, composição, M4/M9 e 842 casos diferenciais (165 CLI,
37 CIR semânticos reassinados e 640 CIR malformados) passaram.
Evidência: `bootstrap/native-record-lifecycle.txt`. Sem benchmarks.

As três importações diretas continuam: `layout_freestanding_source`,
`layout_process_cir` e `layout_validate_tokens`. Próximo trabalho:
migrar a construção coletiva dos índices de escopos a partir de
projeções/assinaturas, reduzir as continuações de validação de corpos
e os efeitos de publicação de documentos. O gate integral de dois runs
e reprodução independente seguem pendentes; não declarar M10 fechado.

## M10 — escopos e parâmetros coletivos (2026-12-30)

Seletores 225–228: materialização e hash dos parâmetros em dois donos
V6; predeclaração de IDs locais e resolução de `value` reservado no
mesmo plano V6; materialização de portas nomeadas e assinaturas
primitivas em workspace V5 mantido pelo documento. O caminho nativo
não constrói mais tabelas ou escolhe crescimento dos escopos em C,
nem faz a reserva separada do workspace de parâmetros. O emissor
continua consumindo o CFG validado; a rotina de frame/index anterior
é apenas referência portátil e de testes.

O aumento de decodeplans a 1.001.529 bytes revelou proximidade do
limite de fonte de 1 MiB. A quinta partição `lifecycleplans` recebe
seletores 218–228, com registro de despacho e ABI de exportação
atualizados. Decodeplans: 792.144 bytes; lifecycleplans: 209.611 bytes.
A preparação M9, os scripts de reconstrução de 11 componentes e o
adaptador portátil incluem o novo módulo. Auditoria comprovou 143 seletores idênticos
(16.443 palavras/PCs, 511 rotas); os 139 anteriores também foram
comparados antes da partição.

Testes incluem 192 oráculos de escopo de parâmetros, 18 de escopo
local com falhas/retry, 128 casos de workspace de assinaturas,
96 de portas nomeadas e 10 continuações de IDs locais. Os descritores
de memória retornam vazios ou vivos conforme o contrato, e não há
publicação parcial. Runtime, composição, M4/M9 e 842 casos diferenciais
(165 CLI, 37 CIR semânticos, 640 malformados) passaram no reader final.
CIR e assembly do novo módulo foram idênticos aos do M9 fixado.
Evidência: `bootstrap/native-collective-scopes.txt`.
Sem benchmarks. O gate integral de dois runs e reprodução independente
seguem pendentes.

Ainda há três importações diretas: `layout_freestanding_source`,
`layout_process_cir`, `layout_validate_tokens`. Próximo trabalho:
reduzir os efeitos e continuações da validação de corpos (declaração,
sequências, arestas e publicação), depois o ciclo do documento.


## M10 — projeções e efeitos de corpos com propriedade AILIG

Seletores 229–231: a projeção de operações/terminadores e seus planos de
lowering passa a uma transação V6, com dois proprietários transferidos
somente após validação; arrays ordenados de objetos usam uma transação
V5 que reserva e materializa suas linhas; resolução tipada de operandos,
mnemônico e efeito escalar passam a uma decisão única em AILIG.
O C preserva somente a adaptação de grants, capacidades físicas, bindings
fixos e publicação dos proprietários validados nesses caminhos. Os planos
anteriores preservam compatibilidade e servem como controles. A variante
portátil mantém implementação independente.

Validação: 609 casos diferenciais de efeito escalar, 842 casos diferenciais
CLI/CIR, falhas de alocação M4/aggregate/heap, runtime, composição e M4/M9.
143 seletores anteriores preservados (16.443 palavras/PCs); 514 casos de
roteamento. Stage1 isolado aceitou 11 módulos e rejeitou 1 ciclo.
O shard lifecycleplans contém 368.419 bytes. Evidência:
`bootstrap/native-body-effects.txt`. Sem benchmarks; gate integral de dois
runs e reprodução independente ainda pendentes.

As importações diretas `layout_freestanding_source`,
`layout_process_cir`, `layout_validate_tokens` permanecem. Próxima
migração: combinar validação da assinatura de entrada, resolução dos alvos,
argumentos e publicação de arestas, respeitando a fronteira de oito grants;
em seguida ciclo do documento. Não substituir dependências por wrappers.


## M10 — assinaturas vinculadas e publicação atômica de arestas

Seletores 232–234. A resolução de entrada compara o contrato de parâmetros
e só retorna o ID após concordância. Para chamadas e saltos, a resolução
canônica produz o registro verificado; uma continuação AILIG recebe a arena
integral, os escopos e o catálogo fixo de hashes/registro, verifica
aridade, tipo, extensão e posição, e retorna ID+1 apenas no sucesso.
O host não recorta a arena de parâmetros do alvo. A fronteira de oito
grants é respeitada sem copiar arenas completas. O catálogo é apenas
adaptação fixa da saída verificada do seletor 178. O seletor 234
combina os efeitos 67/68 do desvio em uma solicitação; o adaptador
valida ambos os destinos e publica juntos via CSR V6, sem aresta parcial
se o segundo destino for inválido. Os seletores anteriores permanecem
compatíveis e o caminho portátil é independente.

Validação funcional: 324 casos de acordo do alvo de entrada, 117 de
argumentos vinculados, publicação atômica e rejeição da continuação
malformada, 227 comparações de efeitos, 842 diferenciais CLI/CIR,
146 seletores anteriores (17.493 palavras/PCs; 517 rotas).
O shard lifecycleplans contém 451.607 bytes. Evidência:
`bootstrap/native-bound-edges.txt`. O gate integral e benchmarks foram
adiados conforme decisão do usuário; reprodução independente pendente.

Ainda existem três importações diretas do host C:
`layout_freestanding_source`, `layout_process_cir` e
`layout_validate_tokens`. Próximo trabalho: materializar escopos de
parâmetros a partir das arenas integrais de assinaturas e migrar
efeitos do ciclo de documento, inclusive propriedade/limpeza e
publicação. Não substituir dependências por wrappers.


## M10 — arenas de assinatura e propriedade do documento

Seletores 235–238. A materialização dos escopos de parâmetros para
validação e assembly consome diretamente o catálogo de assinaturas e
a arena integral de parâmetros, valida o índice/intervalo/aridade e
adota os dois proprietários V6. A verificação do bloco de entrada
também lê ambos os catálogos integrais. O seletor 237 determina a
classificação CIR (esquema, perfil, presença de null) e a extensão
consumida no próprio plano de continuação, sem consultas C intermediárias.
O seletor 238 reserva coletivamente a sequência de efeitos e a tabela
retida de funções/blocos; os descritores são preservados até o consumo
e liberados depois dos proprietários internos, sem publicação parcial.
O adaptador só fornece os grants, dimensões ABI e efeitos físicos.
O caminho portátil permanece independente.

Validação: 387 acordos de entrada em duas arenas; 30 materializações
semânticas/AMD64 a partir de registros, seis rejeições e retry;
38 classificações/extensões de documentos, 23 casos de propriedade
da sequência/tabela; 227 comparações dirigidas de efeitos; 124/120
falhas de saída owned/borrowed e 191 falhas da arena de tokens;
M4/M9 com CIR/assembly e execução compatíveis. 842 diferenciais no
candidato anterior à restauração da ordem exata do seletor legado 232
(fora da rota de produção); no artefato final, auditoria de 149
seletores anteriores (18.043 palavras/PCs e 521 rotas) e testes
funcionais acima passaram. Shard lifecycleplans: 529.626 bytes.
Evidência: `bootstrap/native-arena-document.txt`.

As três importações diretas `layout_freestanding_source`,
`layout_process_cir`, `layout_validate_tokens` permanecem.
Próximo trabalho: migrar a identidade canônica e vínculo do corpo
ao catálogo, os efeitos de publicação do documento/token e os
adaptadores de saída, sem substituir dependências por wrappers.
Gate integral e benchmarks adiados; reprodução independente pendente.

### M10 — identidade canônica e vinculação de corpos (2026-12-30)

Seletores 239–241: a projeção de identidade verifica o esquema, o campo
readonly, os limites e a omissão canônica do hash, e compara o digest
com os bytes esperados; a projeção de corpo verifica a igualdade exata
da interface e a entrada no catálogo; a marcação de assinatura faz a
consulta indexada e publica a contagem distinta de referências.
Operação genérica V6 EQUAL_BYTES (25): comparação de regiões de bytes
com limites e combustível verificados, sem escrita e sem callbacks.
A versão portátil mantém as referências independentes. O C ainda
liga as regiões físicas e orquestra o SHA-256 e a publicação geral.
Foram aprovados os testes nativos e portáteis, 45 novos casos CIR,
oráculos de igualdade V6, 227 comparações dirigidas, 842 diferenciais
(165 CLI, 37 CIR re-assinados, 640 mutações), M4/M9 e a compatibilidade de 153 seletores anteriores (18.561 palavras/PCs e
524 rotas). Artefato lifecycleplans: 569.225 bytes.
Evidência: `bootstrap/native-identity-binding.txt`.

As três importações diretas `layout_freestanding_source`,
`layout_process_cir`, `layout_validate_tokens` permanecem.
Próximo trabalho: migrar a orquestração de digest e os efeitos de
publicação do documento/token e adaptadores de saída, sem wrappers.
Gate integral e benchmarks adiados; reprodução independente pendente.

### M10 — SHA-256, publicação e extensão de documentos (2026-12-30)

Seletores 242–244: o plano SHA-256 governa toda a inicialização, o
preenchimento das duas regiões, leitura, extensão de palavras, rodadas,
soma do estado e publicação hexadecimal. Os 100 slots de trabalho
são uma concessão fixa; o adaptador apenas liga regiões e despacha
primitivas escalares AILIG já compiladas, sem laços SHA em C. A versão
portátil mantém o SHA em C como referência independente. O plano de
publicação controla a validade dos metadados e escreve o comprimento
dos resultados somente após sucesso. O plano 243 usa a máquina V3 para conferir o terminador NUL em uma região de leitura. A saída permanece privada durante a revalidação do CIR. O plano de bytes controla igualdade
canônica, reconhecimento do prefixo de registro e a extensão newline/NUL
com preflight. Ponteiros e liberação física da memória ainda são
responsabilidade do adaptador. A geração das instruções é verificável,
sem novo opcode ou wrapper de serviço C.

Aprovados vetores SHA independentes, concessões e falhas de combustível,
426 casos de bytes/terminação, publicação borrowed/owned, 191 falhas
de alocação de tokens, 227 comparações dirigidas, 842 diferenciais no
artefato final (165 CLI, 37 CIR re-assinados, 640 mutações), M4/M9 e
preservação de 156 seletores anteriores (18.824 palavras/PCs, 527 rotas).
Shard lifecycleplans: 602.279 bytes.
Evidência: `bootstrap/native-sha-publication.txt`.

As três importações diretas `layout_freestanding_source`,
`layout_process_cir`, `layout_validate_tokens` permanecem. Próximo
trabalho: integrar os proprietários de metadados e as chamadas de
efeitos de análise/emissão em continuidades AILIG, até remover os
serviços C, sem substituí-los por wrappers. O perfil de memória atual
ainda não expressa diretamente a rotina SHA completa com múltiplas
concessões/bitwise; o plano limitado evita depender desse suporte.
A próxima etapa estrutural é testar/expandir as combinações de memória
necessárias (múltiplas regiões, estado de controle e operações escalares)
para implementar os efeitos de análise/emissão em AILIG propriamente
dito. Não introduzir callbacks que simplesmente executem os três serviços
C residuais. Preservar concessões, efeitos de erro e oráculos portáteis.
Gate integral, otimização de execução e reprodução independente continuam
pendentes; nenhum benchmark executado nesta fase.

### M10 — aritmética de memória e limite estrutural de ciclos (2026-12-30)

Seletores 245–250: classificação exata, tipagem, forma CIR e emissão
AMD64 para `u64.sub.wrapping`, `u64.mul.wrapping`, `u64.and`, `u64.or`
e `u64.xor` em caminhos de referências emprestadas, buffers u64 e
slices/arrays de bytes já admitidos. As operações são puras, exigem dois
operandos u64 e produzem u64; o protocolo de concessões, alinhamento,
limites, expiração e efeitos de memória não foi ampliado. A forma CIR
é a já existente para operações binárias; não há novo opcode da VM.
O backend Python e o caminho C portátil foram ampliados como referências;
o caminho nativo utiliza planos AILIG e apenas materializa instruções.
O gerador agora rejeita expressamente índices de registradores fora de
0–15. A auditoria preserva todos os 159 seletores anteriores.

Evidência: `bootstrap/native-memory-binary.txt`. O teste
`python -m tools.bootstrap.test_memory_binary READER` valida os três
perfis, CIR, assembly fonte/CIR, tipos incorretos, opcodes desconhecidos
e execução AMD64. Integrado ao gate futuro de rebuild.

**Limite estrutural confirmado:** o CIR estruturado 0.3/0.4 exige grafo
de blocos acíclico (`_validate_structured_body` e `call_graph_0_4.order`).
A análise de escopos inseguros de memória e a análise de proveniência
também dependem da ordem DAG. A fixture `borrowed_cycle.ailig` é rejeitada
pelo validador Python e pelo leitor nativo. Não relaxar essa garantia
na versão congelada. Uma extensão versionada deverá definir repetição
limitada explícita, estado inicial e de retorno, concessões/invariantes
de empréstimo entre iterações, combustível/limites e prova de equivalência
entre os validadores Python/Rust, interpretador e emissor nativo. Antes
de adotá-la, verificar caminhos de repetição pelos planos limitados já
existentes, que não exigem ciclos no grafo de um corpo de memória.
Operações com trap, shifts, chamadas/saídas de efeitos complexos e
concessões múltiplas arbitrárias permanecem fora desta extensão.

Continuam as três importações diretas `layout_freestanding_source`,
`layout_process_cir`, `layout_validate_tokens`. Não foram substituídas
por wrappers. A próxima etapa deve resolver a representação de repetição
e os efeitos complexos das continuidades de análise/emissão, sem modificar
silenciosamente o contrato congelado. Nenhum benchmark ou gate integral;
otimização de desempenho e reprodução independente continuam pendentes.

### M10 — repetição limitada e proveniência direta (2026-12-30)

A repetição necessária ao bootstrap pode executar na máquina de palavras
existente. O CIR 0.3/0.4 continua acíclico: nenhum opcode novo, alteração
normativa, callback de serviço C ou importação adicional. Seletores
251–253:

- 251 percorre todos os blocos contíguos de uma função e suas operações;
  valida a extensão, limites de blocos/operações, contagem verificada e
  callee. Contagem e emissão usam o mesmo plano, com concessão de saída
  exata. O adaptador não percorre mais os blocos/chamadas internamente.
- 252 consome diretamente descritores de arestas, tags dos destinos,
  slots e estados de empréstimo. A mesma regra de junção anterior
  verifica identidade, transferência de proprietários e máscaras de
  retorno. A projeção intermediária C de arestas foi removida.
- 253 reúne leitura de metadados das operações, resolução do resumo do
  callee, transições de empréstimo e marcação da identidade liberada
  em uma repetição com estado. As regras escalares 74/75 permanecem
  autoritativas. Não há matrizes intermediárias de metadados/free no
  caminho de produção. Os planos anteriores 73/79/118/208/209 continuam
  disponíveis para comparação e compatibilidade. Em falha, escritas
  parciais permanecem privadas à função rejeitada; não são publicadas.

As concessões são vinculadas por extensão e por ABI estático; contagem,
índices, combustível, limites e não sobreposição são verificados pela
máquina. Esse recorte comprova repetição segura no runtime experimental,
não constitui suporte geral a laços em programas AILIG. O nível externo
ainda liga concessões não contíguas e coordena validação/proveniência por
função/bloco. Próxima etapa: continuar a composição das fases em AILIG
sem simplesmente adotar callbacks para os serviços C. Uma extensão
normativa de laço só deve ser desenvolvida se a repetição limitada não
for suficiente para a migração.

Evidência: `bootstrap/native-memory-repeat.txt`. Permanecem as três
importações diretas `layout_freestanding_source`, `layout_process_cir`,
`layout_validate_tokens`. Gate integral, benchmark/otimização e
reprodução independente continuam pendentes.

### M10 — proveniência integral por função e CFG direto (2026-12-30)

Seletor 254 compõe, na geração do plano AILIG, a ordenação topológica
direta do CFG, a entrada dos empréstimos, as operações e as junções de
todos os blocos de uma função. Uma única execução da máquina de palavras
V5 recebe sete concessões; não há chamada recursiva da VM nem opcode
novo. Os subplanos são incorporados com rótulos e regiões remapeados e
seus resultados controlam a etapa seguinte. Índices de blocos, extensão
dos descritores, slots ativos, contagem total e combustível são
verificados. A ordem direta usa Kahn com raiz única entry, destino
válido e processamento de todos os vértices; ciclos e componentes
desconectados rejeitam antes da proveniência.

Removidos do caminho nativo as concessões e alocações intermediárias
de CSR do CFG, o laço C por bloco e as chamadas separadas da máquina
de palavras por entrada/operações/junção. A memória de trabalho da
função é limitada (255 blocos, até 258 slots, controle e estados);
a tabela de graus é reutilizada como marcação de visitados. O adaptador
usa áreas fixas de stack, em vez das antigas alocações temporárias
do CFG, e publica a máscara de retorno apenas após sucesso. A versão
por bloco e o modo de ordem fornecida existem para oráculos; as regras
escalares e os planos 76/251–253 permanecem compatíveis.

Aprovados 256 comparações de proveniência (92 aceitas/164 rejeitadas),
oito topologias até 255 blocos com ordem física invertida, seis
rejeições explícitas de CFG/ordem inválidos, 223 comparações CLI de
memória, 1.152 execuções AMD64 da suíte binária, oráculos nativo e
portátil, M4/M9 e os 168 seletores anteriores (20.187 palavras/PCs,
537 rotas). Artefato lifecycleplans: 858.818 bytes.
Evidência: `bootstrap/native-path-provenance.txt`.

Próximo limite estrutural: a unidade do plano agora é a função, pois
cada uma das até 64 funções mantém uma alocação independente de
blocos, enquanto a máquina admite no máximo oito concessões simultâneas.
O desenho seguinte deve substituir esses proprietários por uma arena
modular de blocos com intervalos/offsets validados, respeitando o
orçamento de 128 MiB e sem manter ponteiros pendentes através de resize.
Não produzir uma simulação de self-host via wrappers C. A divisão dos
seletores em shards deve ser revisitada antes do limite de fonte de
1 MiB. A norma CIR 0.3/0.4 continua acíclica.

Permanecem `layout_freestanding_source`, `layout_process_cir`,
`layout_validate_tokens`. Nenhum benchmark nem gate integral de
bootstrap; otimização e reprodução independente seguem pendentes.


## M10 — arena modular e CSR direto (2026-12-30)

Implementados os seletores 255–257. O bloqueio de alocações de blocos
não contíguas da etapa anterior foi resolvido: fonte e CIR usam uma
arena nativa compartilhada de até 1137 blocos (128 MiB), com offsets
validados antes de vincular ponteiros. O AILIG controla crescimento,
partição, contagem e emissão CSR do grafo de chamadas de todo o módulo.
O host C não repete mais a contagem/emissão por função. O caminho C
portável permanece como referência; o aproveitamento do espaço comum
pode admitir módulos antes rejeitados por capacidade fragmentada.

Validados: 187 comparações CLI em 41 fontes; oráculos de arena e
falhas do provedor, limite físico exato, composição de até 64 funções;
169 seletores anteriores preservados; suíte binária e oráculos JSON/CIR.
Evidência: `bootstrap/native-module-arena.txt`.

Próximo passo: o seletor 254 ainda exige grants locais com base zero
e scratch por função. Refatorar os endereços para intervalos modulares
verificados ou estabelecer vistas dinâmicas checadas, permitindo
compor o processamento em ordem de dependência sem callback C.
Dividir o shard lifecycle antes de exceder 1 MiB (agora 890357 bytes).
Continuam os três imports C: `layout_freestanding_source`,
`layout_process_cir`, `layout_validate_tokens`. Sem benchmark nem
gate integral de bootstrap; reprodução independente ainda pendente.

## M10 — proveniência modular (2026-12-30)

Os planos 258–260 em `graphplans` assumem a ordenação e a proveniência
do módulo, as assinaturas e quatro etapas de tipagem por bloco. A
composição de terminadores ainda precisa de acesso à arena de blocos.
O plano 260 já ocupa as oito regiões V5. Vincular a arena completa
sobre as operações graváveis violaria a regra de não sobreposição.
A próxima etapa é usar uma única região com offsets e limites por campo.
Permanecem os três imports C e a validação integral do bootstrap.
Ver `bootstrap/native-module-provenance.txt`.
