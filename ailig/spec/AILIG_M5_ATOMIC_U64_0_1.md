# M5 · Contrato experimental de atomics u64

Alvo inicial: x86-64, endianness little-endian e RAM coerente write-back.
Uma célula ocupa oito bytes e tem alinhamento mínimo de oito bytes. A
célula começa inicializada e permanece viva até que todos os participantes
tenham terminado de acessá-la. O ambiente de execução fornece a célula à
fixture pelo primeiro argumento do ABI x86-64. A entrada CIR exige uma célula atômica tipada e o efeito de
sincronização. O chamador nativo é responsável pela validade do endereço,
pela proveniência, pelo alinhamento e pelo tempo de vida físico da célula.

| Operação | Ordem admitida nesta revisão | Lowering x86-64 |
|---|---|---|
| Load u64 | Relaxed ou Acquire | MOV de memória |
| Load u64 | SeqCst | MFENCE seguida de MOV de memória |
| Store u64 | Relaxed ou Release | MOV para memória |
| Store u64 | SeqCst | XCHG com memória, descarta o valor anterior |
| Exchange u64 | Ordens de leitura-modificação-escrita | XCHG com memória, devolve o valor anterior |
| Fetch-add u64 | Ordens de leitura-modificação-escrita | LOCK XADD |
| Compare-exchange forte u64 | Pares de sucesso e falha | LOCK CMPXCHG |
| Fetch-sub u64 | Ordens de leitura-modificação-escrita | Negação modular seguida de LOCK XADD |
| Fetch-and, fetch-or, fetch-xor u64 | Ordens de leitura-modificação-escrita | Tentativas com LOCK CMPXCHG |
| Fence | Acquire, Release, AcqRel ou SeqCst | MFENCE |

O fetch-add devolve o valor anterior e soma módulo 2^64. O load acquire
que observa um store release na mesma célula recebe a publicação das
operações anteriores ao store. As operações SeqCst
participam da ordem total exigida para as operações SeqCst. O lowering
deve preservar as fronteiras de ordenação ao introduzir otimizações.

Acesso concorrente conflitante pela interface comum é inválido. Os
participantes devem usar atomics durante o compartilhamento ou provar
ordenação e exclusividade antes de qualquer acesso comum. Volatile terá
contrato próprio. MMIO, DMA, outros tipos de cache, células desalinhadas
e outras combinações de operação e ordenação estão fora desta revisão.

A fixture registra as instruções e executa contagem concorrente e
publicação release/acquire com duas células atômicas. A revisão 0.1
fornece um CIR experimental para emissão de funções ABI individuais.
O CIR estruturado admite barreiras e nove operações sobre referência única
`u64`. Inclui load, store, exchange, cinco variantes de fetch e CAS forte.
A emissão aceita empréstimos internos de células locais e fluxo acíclico.
Células compartilhadas entre threads permanecem na interface especializada.
O teste de execução exercita resultados observáveis em um host x86-64.
A descrição de ordenação do alvo vem do [Intel SDM, vol. 3A](https://cdrdv2-public.intel.com/874240/325462-090-sdm-vol-1-2abcd-3abcd-4.pdf).

Execute: `sh docs/fixtures/check_ailig_m5_atomic_u64.sh`.


## Entrada do emissor

O formato canônico `ailig.atomic-u64-cir/0.1` tem os campos `schema`,
`profile`, `opcode`, `order`, `parameters`, `result` e `effects`.
O perfil é `freestanding` e o efeito declarado é `synchronization`.
A assinatura de cada opcode usa `atomic-cell-u64-wb` para a célula,
`u64` para valores e `unit` para operações sem retorno. A ordem
sequencialmente consistente usa `seq_cst`. O emissor ELF64 verifica
os campos, a ordem e a assinatura antes de substituir a saída.
Ele reutiliza os hashes de CIR, ABI, backend, assembler e objeto.
A fixture concorrente liga os objetos gerados pelo emissor ao harness C.

## Fonte experimental

O emissor aceita `--source` com uma declaração atômica por arquivo.

```text
ailig atomic 0.1
profile freestanding
signature (atomic-cell-u64-wb, u64) -> u64
effect synchronization
atomic fetch-add seq_cst
```

Use `--entry-symbol` para definir o símbolo ELF. O recibo inclui a identidade
da fonte e um mapa com as linhas físicas das declarações e o hash do CIR.
A fixture compara os quatro objetos obtidos a partir da fonte com os gerados
pelo mesmo CIR fornecido diretamente e executa os objetos da fonte.

## Sequências de operações

O CIR canônico `ailig.atomic-u64-sequence-cir/0.1` aceita de 1 a 64
operações em ordem explícita sobre uma ou duas células. A função recebe as células
e um argumento `u64` e retorna o último resultado `u64` observado.
Cada operação declara `opcode` e `order`. Store, exchange e fetch-add exigem `value`
igual a `argument` ou `previous`. `previous` referencia o último resultado
`u64` e precisa estar disponível na execução. Uma barreira ou um store
preserva esse resultado. O emissor rejeita uma sequência sem resultado.
A fonte de sequência usa o cabeçalho `ailig atomic sequence 0.1` e
uma declaração `atomic` por operação, na ordem de execução. Store e
fetch-add e exchange recebem `argument` ou `previous` após a ordem. Exemplo:

```text
ailig atomic sequence 0.1
profile freestanding
signature (atomic-cell-u64-wb, u64) -> u64
effect synchronization
atomic store release argument
atomic fence seq_cst
atomic load acquire
atomic fetch-add seq_cst previous
```

O mapa de origem inclui todas as operações. A fixture compara os bytes ELF64
da fonte e do CIR canônico antes de executar o objeto gerado da fonte.

## Operações escalares em sequências

Uma sequência aceita `scalar u64.add.wrapping argument` e as variantes
`u64.sub.wrapping`, `u64.mul.wrapping`, `u64.and`, `u64.or` e `u64.xor`.
O último resultado ocupa o operando esquerdo. O direito é `argument` ou
`previous`. O resultado passa a ser o novo `previous`. No CIR, a operação
escalar declara apenas `opcode` e `value`. Ela usa as regras do backend
escalar e exige um resultado anterior. A ordem das operações atômicas é
preservada, e a composição não torna a sequência inteira indivisível.

## Evidência nativa de ordenação

A fixture de store buffering executa 2.000 rodadas por variante. Duas
threads escrevem 1 na própria célula e leem a célula da outra thread.
Uma variante usa escritas e leituras SeqCst. A segunda usa acessos
relaxed com uma barreira SeqCst emitida pelo AILIG entre a escrita e a
leitura. Ambas rejeitam a observação de dois zeros na mesma rodada.
A evidência é empírica e se limita a Linux x86-64 com RAM coerente.
A troca é testada pelo valor anterior e pelo conteúdo novo.

## Compare-exchange forte

A assinatura individual é `(atomic-cell-u64-wb, u64, u64) -> u64`, com
valor esperado e substituto nessa ordem. A operação grava o substituto
se o valor observado for igual ao esperado e sempre devolve o valor
observado. O chamador compara esse retorno com o esperado para determinar
o sucesso. Sem `failure_order`, a forma original exige SeqCst nos dois resultados.

Em uma sequência, `atomic compare-exchange seq_cst previous argument`
usa o último resultado como esperado e o argumento como substituto.
No JSON, os campos são `expected` e `value`. Cada um admite `argument`
ou `previous`. O valor observado passa a ser o novo `previous`.
A fixture verifica sucesso, falha sem mudança de conteúdo e equivalência
entre o objeto gerado de fonte e o gerado do CIR para a sequência.

## Sequências com duas células

A assinatura `(atomic-cell-u64-wb, atomic-cell-u64-wb, u64) -> u64`
identifica as células pelas posições 0 e 1 no ABI. Cada operação que
acessa RAM seleciona a célula com `cell0` ou `cell1` no fim da linha
em fonte. No CIR, o campo `cell` contém o índice inteiro. Fences e
operações escalares não recebem índice. As sequências de uma célula
continuam usando o destino implícito. Os endereços continuam sujeitos
ao contrato de alinhamento, proveniência e tempo de vida do chamador.
A fixture publica um payload e um sinal em células diferentes e verifica
2.000 handshakes com um consumidor acquire.

## Validação de endereços na entrada

Com `--terminal-traps`, o emissor testa todos os endereços de células
declarados na assinatura antes de qualquer acesso à memória da função.
Endereço nulo ou desalinhado emite `UD2`. A fixture observa `SIGILL` e
verifica que as duas células compartilhadas preservam seus valores mesmo
quando apenas a segunda entrada é inválida. A opção cobre nulidade e
alinhamento. O chamador continua responsável pela proveniência, pelo
tempo de vida e pelo tipo físico de memória.

## Operações read-modify-write adicionais

`fetch-sub`, `fetch-and`, `fetch-or` e `fetch-xor` recebem a célula e um
`u64`, retornam o valor anterior e aceitam as ordens de leitura-modificação-escrita abaixo. A subtração tem
wraparound módulo 2^64. As operações bit a bit recalculam o resultado
quando a comparação falha devido à concorrência. Uma chamada individual
não tem limite de tentativas. Em sequência, o operando segue a regra
`argument` ou `previous`. A fixture verifica resultados e conteúdo final,
duas operações bit a bit na mesma função e quatro threads publicando bits
diferentes com `fetch-or` na mesma célula.

## Ordens de leitura-modificação-escrita

Exchange e todas as operações fetch aceitam `relaxed`, `acquire`, `release`,
`acq_rel` e `seq_cst`. O backend x86-64 usa a mesma instrução bloqueada
nessas ordens e pode oferecer ordenação mais forte que a declarada.
Compare-exchange valida o par de ordens conforme a tabela abaixo.
Load release, store acquire, fence relaxed e `consume` são rejeitados.
O CIR conserva a ordem declarada mesmo quando o código de máquina coincide.

## Pares de ordem do compare-exchange

| Sucesso | Falha admitida |
|---|---|
| `relaxed` | `relaxed` |
| `acquire` | `relaxed`, `acquire` |
| `release` | `relaxed` |
| `acq_rel` | `relaxed`, `acquire` |
| `seq_cst` | `relaxed`, `acquire`, `seq_cst` |

Use `failure_order` no CIR ou `failure=acquire` ao final da linha de fonte.
Por exemplo, `atomic compare-exchange acq_rel previous argument failure=acquire`.
O backend preserva as duas ordens no CIR e emite `LOCK CMPXCHG`, com
ordenação de máquina possivelmente mais forte que a declarada.

## Pacote Linux instalado

O comando `python PREFIX/bundle.py native-smoke PREFIX` verifica também a
fonte `examples/m5_atomic_u64.ailig`. A fixture compila duas vezes, compara
os bytes dos objetos e verifica `LOCK XADD`, `MFENCE` e `UD2`. Depois liga
o ELF e verifica o resultado 42 e o conteúdo das duas células. O recibo
`atomic` registra os hashes de emissão, linker, executável e desassemblagem.

## Barreira no CIR estruturado de memória

Um módulo `ailig memory 0.4` de perfil systems ou freestanding pode usar
`atomic.fence` quando a assinatura da função declara `synchronization`.
A operação não recebe entradas, devolve unit e declara esse efeito. O
campo `order` aceita acquire, release, acq_rel ou seq_cst. Exemplo:

```text
let barrier:unit = atomic.fence {"effects":["synchronization"],"inputs":[],"order":"acquire"}
```

Os interpretadores sequenciais Python e Rust registram a operação no
trace e devolvem unit. A execução sequencial não modela interleavings.
O backend ELF64 preserva a posição da barreira entre operações de pilha
e emite MFENCE na posição indicada pelo fluxo freestanding.

## Fetch-add no CIR estruturado de memória

`atomic.fetch-add` recebe uma referência única a `u64` e um incremento
`u64`. A função declara `memory` e `synchronization`. A operação aceita as
cinco ordens de leitura-modificação-escrita e retorna o valor anterior,
gravando a soma módulo 2^64. Os interpretadores exercitam esse contrato
sequencialmente. O backend freestanding emite LOCK XADD para um slot
correspondente a uma alocação de pilha local e viva. Células compartilhadas
pelo ABI continuam no CIR especializado.

```text
let old:u64 = atomic.fetch-add {"effects":["memory","synchronization"],"inputs":[{"name":"reference","source":"cell:value","type":"ref"},{"name":"value","source":"param:b","type":"u64"}],"order":"acq_rel"}
```

## Leitura, escrita e troca no CIR estruturado

`atomic.load`, `atomic.store` e `atomic.exchange` usam a mesma referência
única `u64` e os efeitos `memory` e `synchronization`. A leitura recebe
somente a referência e retorna o conteúdo. A escrita recebe também um
`u64` e devolve unit. A troca grava o operando e retorna o valor anterior.
A ordem de cada operação segue a tabela do contrato. O backend aplica as
mesmas regras da emissão especializada a slots locais vivos na pilha.
A fixture verifica a escrita e a troca SeqCst/AcqRel, a leitura e a
rejeição de ordens incompatíveis.

## Operações fetch adicionais no CIR estruturado

`atomic.fetch-sub`, `atomic.fetch-and`, `atomic.fetch-or` e
`atomic.fetch-xor` têm a mesma assinatura e os mesmos efeitos de
`atomic.fetch-add`. As cinco ordens do contrato são aceitas. Os
interpretadores compartilham as regras de atualização escalar u64.
O backend ELF64 reutiliza as regras de emissão atômica em slots locais
vivos. A fixture compara o valor anterior e o conteúdo final da célula,
incluindo subtração com wraparound e operações sobre máscaras distintas.

## Compare-exchange no CIR estruturado

`atomic.compare-exchange` recebe os ports `expected`, `reference` e
`value`. A referência é única e aponta para um `u64`. A operação declara
`memory` e `synchronization` e exige `order` e `failure_order`
explícitas. Os pares seguem a mesma tabela do CIR especializado.
O ELF64 usa `LOCK CMPXCHG` para a célula de pilha viva. O valor observado
retorna tanto no sucesso quanto na falha. A escrita acontece no sucesso.

O smoke do pacote Linux instalado também compila
`examples/m5_structured_cas_u64.ailig` duas vezes e compara os objetos.
O executável ligado verifica o conteúdo da célula nos caminhos de falha
e sucesso. O recibo `structured_compare_exchange` vincula a fonte, o
objeto e a desassemblagem que contém `LOCK CMPXCHG`.

## Empréstimo de células entre funções

O backend ELF64 admite chamadas internas `call.memory` com
`ownership=borrow` em corpos freestanding acíclicos. A entrada pública
continua `(u64, u64) -> u64`. Um chamador pode emprestar uma célula
`u64` viva da sua pilha por referência única. O receptor pode operar sobre
a célula e emprestá-la a outra função interna. O endereço continua
apontando para a alocação original e o chamador recupera seu uso ao
retorno. A ABI interna admite até seis argumentos escalares ou referências
únicas `u64`, com resultado `u64` ou `unit`.

A emissão rejeita passagem por movimento, empréstimos duplicados da
mesma célula na mesma chamada, referências liberadas e liberação de uma
referência emprestada pelo receptor. Resultados de referência, ponteiros
brutos, statics e junções de proveniência divergente seguem fora dessa emissão.
A fixture verifica propagação por duas chamadas, compare-exchange com e
sem escrita, reutilização da célula no chamador e emissão reproduzível.

## Composição nativa com fluxo acíclico

Em `ailig memory 0.4`, os blocos podem usar as regras escalares ELF64 de
`u64` para somas, subtrações, multiplicações, lógica bit a bit, comparações,
divisão, resto e deslocamentos. Os literais escalares incluem `u32` e `bool`.
Operações com falha aritmética exigem `--terminal-traps`. Nesse ambiente,
overflow verificado, divisão por zero e deslocamento inválido terminam em
`UD2`. Um trap encerra a execução e não desfaz escritas anteriores.

Os saltos passam argumentos por posição. Cada aresta transfere uma vez
cada alocação local viva. Uma referência emprestada pode deixar de ser
usada, mas jamais aparecer duas vezes na mesma aresta. O compilador visita
o grafo em ordem topológica. Uma junção só admite uma referência cuja
origem e condição de empréstimo coincidem em todos os predecessores.
Essa política conservadora também rejeita programas em que células diferentes
chegariam ao mesmo parâmetro em caminhos mutuamente exclusivos.

Em `examples/m5_atomic_flow.ailig` a comparação com 41 escolhe entre
adição modular no sucesso e subtração modular na falha. A junção libera
a célula uma vez. O smoke Linux exige os resultados 84 para (41, 42) e
2⁶⁴ − 2 para (40, 42). O recibo `atomic_flow` vincula fonte, objeto e
desassemblagem. Os interpretadores comparam também o estado final da memória.

Os testes de concorrência com células ABI em RAM coerente e os recibos
sequenciais de memória estruturada são evidências distintas. O próximo
contrato deve explicitar a transição de posse exclusiva para compartilhada,
quais acessos comuns ficam proibidos e quando a exclusividade retorna.
Volatile, MMIO e DMA exigem especificações e simulações separadas.

## Compartilhamento com duas tarefas

O [ADR 0025](../adr/0025-shared-sc-oracle.md) descreve a publicação, o uso concorrente e a retomada exclusiva das células de ABI. A comparação com o conjunto exaustivo de resultados é limitada a sequências seq_cst.
