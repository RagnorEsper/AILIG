# Handoff da AILIG independente

A linha de desenvolvimento está em `RagnorEsper/AILIG`. O histórico
começa neste repositório. A origem da árvore inicial da linguagem é o commit
`2b15ba06f61f91c275e9a054371f335a25d33a83` do repositório anterior, no PR
que acrescentou Apache-2.0, autoria e avisos por alvo.

Os registros M0–M3 preservam evidências do repositório de origem.
O [roadmap](../AILIG_RESEARCH_AND_ROADMAP.md) reúne os critérios de saída
e o estado do repositório independente.

O inventário Cargo por alvo e a proveniência dos runtimes dos ZIPs precisam de
validação antes da distribuição pública de binários. A raiz inclui Apache-2.0
e o aviso de copyright de Renato de Paula Moreira.

## Retomada em 16/12/2026

Consulte o [estado atual](CURRENT_STATE.md) e o [roteiro de retomada](RECOVERY_PROMPT.md).
A `main` recebeu o M4 e a primeira etapa do M5 pelos PRs #2, #4 e #3.
A sequência de trabalho é [#5](https://github.com/RagnorEsper/AILIG/pull/5),
[#6](https://github.com/RagnorEsper/AILIG/pull/6) e
[#7](https://github.com/RagnorEsper/AILIG/pull/7). Confira as bases antes de integrar.
Os aceites de [M5](../docs/AILIG_M5_ACCEPTANCE.json),
[M6](../docs/AILIG_M6_ACCEPTANCE.json) e [M7](../docs/AILIG_M7_ACCEPTANCE.json)
permanecem vinculados às revisões e ambientes indicados em cada registro.

A revisão anterior ao M8 protege as entradas do emissor, valida a assinatura
de inicialização e confere a estrutura de edições locais nos dois runtimes.
O M8 continua parcial. As seções seguintes preservam o histórico do M4.

## Continuação do M4 no repositório independente

A branch M4 passou a baixar argumentos u64 por pilha nas chamadas diretas.
Os nove testes locais passaram, incluindo casos de 7, 8 e 9 argumentos.
As chamadas indiretas fechadas são a próxima extensão do backend.

O PR #1 foi integrado em `7b840d0` após nove workflows bem-sucedidos no
seu HEAD. O incremento seguinte acrescenta lowering de `call.table` com
seletores `u32`, destinos locais tipados e trap terminal fora da tabela.
A fixture do M4 verifica os destinos válidos contra o interpretador.
M4 continua em implementação. As próximas frentes são memória e ligação
entre módulos.

Em 2026-12-04, a segunda tentativa no GitHub Actions passou em ELF64 e M3.
A conformance detectou o hash desatualizado do roadmap. O inventário e
a referência foram regenerados e verificados localmente.

O backend também aceita símbolos de entrada distintos para ligar dois objetos
AILIG independentes ao mesmo executável. A suíte local M4 passou com 12 testes,
e a validação M3 passou com 15 testes Python e as fixtures de ABI.
Chamadas AILIG entre módulos via relocações e lowering de memória seguem pendentes.

O incremental seguinte particiona um CIR canônico em chamador e função folha,
com símbolo hidden vinculado à identidade do CIR e relocação R_X86_64_PC32.
A suíte ELF64 passou localmente com 14 testes e M3 passou com 15 testes Python
mais as fixtures de ABI. Ligação tipada de CIR distintos e memória seguem pendentes.

O emissor baixa literais u64, u32 e bool. A fixture confronta os dois braços
de um desvio literal com o interpretador e usa o maior u64 junto com um
seletor literal de call.table. Passaram 15 testes locais M4 e 15 M3,
além das fixtures de ABI.

O emissor ELF64 cobre subtração e multiplicação u64 wrapping/saturating,
além de and/or/xor. A suíte M4 passou com 16 testes locais, incluindo 77
comparações com o avaliador. As fixtures de ABI, os 15 testes M3 e o
inventário da linguagem também passaram.

O backend cobre operações escalares u64 sem conversões, incluindo resto,
deslocamentos, comparações e traps de aritmética. Foram verificados 18 testes
M4, 15 M3, fixtures de ABI, registros e inventário. M4 ainda exige memória,
ligação tipada de CIR distintos e execução a partir do pacote instalado.

O candidato M4 agora compila fonte, baixa acesso a u64 na pilha, liga um
provedor tipado compilado de CIR separado e inclui o compilador no ZIP
Linux x86-64. Passaram localmente 20 testes M4, 15 M3, 7 de bundle, ABI,
matriz, inventário e um smoke instalado com binários auxiliares de teste
não usados na execução nativa. A aceitação aguarda o CI do candidato,
incluindo o pacote com binários Rust reais e a conformance.

## Aceite do M4

O M4 foi aceito para o alvo experimental Linux x86-64 no candidato
`176cddb`, após nove workflows aprovados, incluindo 42 jobs de conformance.
O registro [AILIG_M4_ACCEPTANCE.json](../docs/AILIG_M4_ACCEPTANCE.json)
vincula as evidências ao commit testado. O próximo marco do roadmap é M5.

## M5 · Atomics u64

A primeira fatia do M5 define células u64 alinhadas em RAM coerente,
load acquire, store release, fetch-add SeqCst e fence SeqCst. A fixture
x86-64 inspeciona as instruções e exercita concorrência e publicação.
A integração dos tipos, efeitos e validação no CIR continua pendente.

O emissor ELF64 agora aceita `ailig.atomic-u64-cir/0.1`, valida tipo,
ordem e efeito e produz os quatro objetos ligados pela fixture concorrente.
Passaram os negativos de assinatura, ordem, efeito e endereço literal,
os 20 testes M4 e as verificações de matriz e inventário. Composição com
CIR geral, sintaxe de fonte e proveniência entre funções seguem pendentes.

A fonte experimental `ailig atomic 0.1` gera o mesmo CIR e objeto ELF64
que a entrada JSON nas quatro operações. O recibo registra um mapa de linhas.
A fixture concorrente executa os objetos gerados da fonte. Composição com
CIR geral e proveniência entre funções continuam pendentes.

O CIR de sequência atômica encadeia store, fence, load e fetch-add sobre
uma célula, com o argumento ou o último resultado como operando. A fixture
valida a execução e rejeita operandos ausentes, indevidos e falta de retorno.
Composição com o CIR geral e sintaxe de fonte para sequências seguem pendentes.

A fonte `ailig atomic sequence 0.1` aceita a sequência com operandos
`argument` e `previous`. A fixture verifica a equivalência ELF64 com o
CIR e as linhas físicas no mapa. Composição com o CIR geral segue pendente.

Sequências atômicas agora incorporam aritmética u64 wrapping e operações
bit a bit do backend escalar. A fixture compila uma sequência mista, compara
fonte e CIR e confere retorno e estado final em casos normal e de wraparound.
O CIR geral segue fora da interface de sequência.

O backend atômico acrescentou load, store e exchange SeqCst, com
XCHG em memória e validação por teste de ordenação em duas threads.
A fixture verificou 2.000 rodadas e os 20 testes locais do M4 passaram.

O emissor agora gera compare-exchange forte SeqCst em fonte e CIR,
individualmente e em sequências. Foram verificados sucesso, falha,
retorno do valor observado e a instrução LOCK CMPXCHG, além de M4 local.

O CIR e a fonte de sequência passaram a selecionar duas células do ABI.
A fixture de publicação liga o objeto gerado e verifica 2.000 handshakes
release/acquire. Seleção omissa, fora da assinatura ou em fence é rejeitada.

O perfil de emissão com `--terminal-traps` valida nulidade e alinhamento
de todas as células na entrada. A fixture confirma SIGILL sem alteração
parcial quando a primeira ou segunda célula do ABI é inválida.

O M5 agora emite `fetch-sub`, `fetch-and`, `fetch-or` e `fetch-xor`
SeqCst em fonte, CIR e sequências. A fixture verifica retornos anteriores,
wraparound, composição e quatro publicadores concorrentes de bits.

O CIR atômico agora valida ordens relaxed em load/store, acquire/release/
acq_rel em fences e todas as cinco ordens em exchange e fetch. Compare-
exchange segue SeqCst. A fixture cobre emissão da fonte, execução nativa
e rejeição de combinações inválidas.

Compare-exchange forte agora aceita pares validados de ordens de sucesso
e falha. A fixture verifica emissão equivalente em fonte e CIR, sucesso,
falha, composição em sequência e rejeição de pares inválidos.

O smoke do pacote Linux agora compila e executa uma sequência atômica
com duas células fora do checkout e verifica emissão reproduzível e
conteúdo final. O teste local passou, assim como os sete testes do bundle
e as verificações de matriz e inventário.

A revisão de 2026-12-07 atualizou guias, roadmap e evidências geradas.
A fixture do M5 agora verifica todos os 25 pares de ordem do
compare-exchange, com nove combinações aceitas e 16 rejeitadas.

A integração ao CIR estruturado de memória começou por `atomic.fence`,
com efeito synchronization, validação Python/Rust e emissão MFENCE.
A fixture local executou a função e inspecionou a posição da barreira.
Células atômicas e operações que as acessam seguem no CIR especializado.

O CIR estruturado ganhou `atomic.fetch-add` sobre referência única u64,
com efeitos memory/synchronization, interpretação sequencial Python/Rust
e LOCK XADD em alocações de pilha locais no ELF64. Células compartilhadas
por ABI permanecem no CIR especializado.

O CIR estruturado agora também inclui `atomic.load`, `atomic.store` e
`atomic.exchange` sobre referências únicas u64. A fixture nativa verifica
retorno anterior, conteúdo final e instruções XCHG e MFENCE.

O CIR estruturado agora aceita fetch-sub, fetch-and, fetch-or e
fetch-xor em células u64 locais. A fixture verifica valor anterior e
conteúdo final. As operações bit a bit mantêm o operando em RCX e usam
R11 para o candidato do compare-exchange.

O compare-exchange forte integra o CIR estruturado com ordens explícitas
de sucesso e falha. As fixtures comparam o valor observado e o estado
final da célula. A emissão ELF64 cobre referências únicas u64 à pilha.

O smoke Linux instalado passou a compilar e executar o compare-exchange
do CIR estruturado fora do checkout, com verificação de conteúdo nos
casos de sucesso e falha e emissão reproduzível.

As oito operações atômicas do CIR estruturado foram inscritas no registro
0.3 para `systems` e `freestanding`, com os efeitos do modelo de memória.
A matriz de compatibilidade e o inventário foram regenerados a partir
do registro atualizado.

A fixture nativa do M5 verifica compare-exchange forte sob disputa em RAM
coerente no Linux x86-64. Quatro threads tentam a mesma transição em
cada uma de 2.000 rodadas com barreira. O teste exige um vencedor por
rodada, a observação do valor atualizado pelos demais participantes e
o contador final exato. A cobertura usa as ordens AcqRel/Acquire do
CIR especializado e a função emitida para o ABI nativo.

Após alterar a fixture nativa, execute
`python -m ailig.language_inventory_0_1 --write` para atualizar o hash
da evidência e a referência pública. O job M5 do commit d199568 passou.
A conformance geral daquele commit parou no inventário desatualizado.

A matriz normativa agora tem um teste de contagem ligado ao registro de
operações vigente. Os testes de char, arrays e records verificam seus
contratos específicos. As dez operações atomic do CIR estruturado
elevaram a contagem do registro de 719 para 729.

A fixture nativa executa duas variantes de store buffering com duas
threads e 2.000 rodadas por variante. Uma usa stores e loads SeqCst.
A outra intercala uma fence SeqCst emitida pelo AILIG entre store e
load relaxed. Ambas rejeitam duas leituras de zero na mesma rodada.
A observação é específica a Linux x86-64 com RAM coerente.

A especificação e o roadmap descrevem a cobertura de ordenação nativa,
a disputa no compare-exchange e o limite atual da emissão estruturada
para células locais na pilha. O workflow M5 passou no commit 85cdf6d.

O backend ELF64 agora emite chamadas internas de memória lineares com
empréstimo de referências únicas u64. O endereço da alocação original
atravessa duas chamadas internas e a célula volta a ser usada pela
entrada. A fixture compara a execução nativa com o interpretador Python
e rejeita movimento, alias de referências únicas, uso após liberação e
liberação pelo receptor do empréstimo.

## Revisão de 15/12/2026

A correção de origens, arrays, limites e ABI está documentada no
[ADR 0023](../ailig/adr/0023-value-origin-and-scalar-admission.md).
Use o [índice de retomada](RECOVERY_PROMPT.md) para localizar o estado
corrente e as decisões. Os registros anteriores descrevem suas respectivas revisões.

O [ADR 0024](../ailig/adr/0024-atomic-stack-flow.md) documenta a composição
nativa de operações escalares, atômicas e memória em fluxos acíclicos.
O comando `ailig check` cobre os formatos dos exemplos instalados.
O reparo por exemplos é uma API experimental de Python. O próximo contrato
deve tratar acesso compartilhado antes de estender o modelo aos dispositivos.
