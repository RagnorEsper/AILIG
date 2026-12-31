# AILIG — roadmap ativo da linguagem de sistemas

## M10 em develop — 2026-12-30

O [plano modular 261](bootstrap/native-module-semantics.txt) resolveu o limite
de regiões na análise dos terminadores. Os planos 259, 261 e 258 cobrem
assinaturas, tipagem, quadros e proveniência. A decodificação e a emissão
ainda dependem da coordenação do host. Permanecem os três imports C e a
validação integral do bootstrap.


Revisão original: 2026-11-01 (`e8da56acf19066694ad7d6ad262c24f7d6239975`).
Atualização de 19/12/2026 no repositório `RagnorEsper/AILIG`.
A [revisão M0–M9](docs/AILIG_M0_M9_REVIEW.md) fixou a referência dos
benchmarks. O aceite técnico do M9 continua restrito aos pacotes de `a50f52f`.
Consulte o [plano pós-M9](project_memory/ROADMAP.md) para a etapa 1B,
a avaliação com modelos e o requisito final de reprodução externa.
As medições e os workflows da revisão original são registros históricos.
Este é o plano ativo da **linguagem**. O objetivo está no
[Charter](ailig/spec/CHARTER.md); a promoção está sujeita à
[matriz normativa](ailig/evidence/normative_matrix_0_1.json) e aos gates existentes.

O [roadmap anterior](docs/history/AILIG_RESEARCH_AND_ROADMAP_BEFORE_2026_11_01.md)
foi preservado integralmente como histórico. Suas datas, contas antigas, contagens e
obrigações de entregar kernel/compatibilidade legado não são o plano ativo da AILIG.
Este plano substitui a sequência antiga R0–R10 e preserva os gates normativos.

## 1. Entrega e limites

Entregar uma linguagem de sistemas para IAs escreverem, analisarem, modificarem,
compilarem e testarem kernels, drivers, bibliotecas, serviços e aplicativos.
Inclui semântica, frontend, CIR, backends, ferramentas, biblioteca de base,
documentação, auditoria e conformance. Não inclui entregar esses produtos de OS,
integrar o modelo local/UI ou implementar compatibilidade Win32/POSIX/Wine.

Fixtures pequenas de programas, boot e dispositivos demonstram expressividade;
não devem crescer para um kernel de produção ou uma coleção de drivers.
Compatibilidade legado não é requisito; contratos físicos do hardware e ABI dos
alvos suportados continuam necessários. A linguagem deve expressar as operações
essenciais sem obrigar o autor a implementá-las em outra linguagem. Compiladores
de bootstrap e ferramentas externas declaradas podem ser usados. Auto-hospedagem
é evolução opcional, não condição de expressividade nem entrega imediata.

Uma linguagem com perfis `pure`, `hosted`, `systems` e `freestanding`, representação
estruturada para IA e projeção humana auditável da mesma semântica. Poder expressar
operação privilegiada não concede autoridade para executá-la. Alterações semânticas
e revisão da ordem normativa de backends exigem ADR e contratos versionados antes
da implementação/promoção. Este roadmap não altera esses contratos por si só.

## 2. Inspeção do projeto real

Foram cruzados código Python/Rust, testes, CLI, schemas, especificações, pacotes e
workflows. Arquivo/schema presente não significa recurso executável. Os números
são inventário, não percentual de conclusão.

| Área | Implementação encontrada | Limite atual |
|---|---|---|
| Fonte/CIR | Parser, formatter, source maps, funções, blocos, branch/jump e ligação pura em Python/Rust | O núcleo compartilhado é puro. Superfícies experimentais de systems/freestanding ainda são parciais |
| Tipos | Inteiros até 128 bits, bool/char, bytes/string limitados, arrays, records, variants, option/Result e floats reproducible-soft | Referências e tipos recursivos têm subconjuntos tipados. Dispatch indireto admite tabelas fechadas |
| Fluxo | CFG/chamadas acíclicos e planos externos de loops contados, condicionais e com memória | Não são laços gerais na fonte; execução contínua e política de pilha/recursão faltam |
| Memória | Layout, regiões, empréstimos, inicialização, alocação, revogação, SSA e pilha escalar nativa | A maior parte do modelo continua interpretada. Proveniência física, escape e unsafe seguem parciais |
| Projetos | Módulos/imports, dependências transitivas, locks, build autocontido, store/aliases, check/test/fmt/run/exec | Build contém CIR executada pelo interpretador |
| Backends | Interpretadores Python/Rust, emissor ELF64 Linux x86-64 e fixtures ligadas fora do checkout | Startup freestanding completo, memória geral e suporte a outros alvos seguem pendentes |
| Hosted | Clock, leitura limitada e create-new autorizado; provider executa uma intenção congelada | Fronteiras especializadas; efeitos intercalados/processos/rede e quotas/recuperação incompletos |
| IA | Edição tipada, transações de CFG, interfaces, projeção e reparo por exemplos | Escopo experimental. Comparação entre modelos reservada para depois da revisão geral |
| Distribuição | Pacotes experimentais Linux/Windows, checksums e instalação/smoke fora do checkout | Não é release pública assinada; conformance externa cobre campanha numérica, não toda a linguagem |
| Confiabilidade | Differential, fuzz, round-trip, registries e CI Windows/Linux | Promoção bloqueada; não há garantia geral de correção/segurança/desempenho |

### Evidências para retomar o trabalho

- Fonte/execução: `ailig/g_structured_parser_0_3.py`, `typed_function_body_0_3.py`,
  `structured_control_flow_0_3.py`, `structured_linked_module_0_3.py` e equivalentes
  em `ailig/validator-rs/src/`; testes `test_g_structured_parser_0_3.py`,
  `test_g_structured_linker_0_3.py`, `test_profile_compatibility_matrix_0_3.py`.
- Loops: `ailig/structured_counted_loop_0_4.py`, `structured_conditional_loop_0_4.py`
  e seus testes. Fuel até 65.536, predicados/passos acíclicos. Não retirar limites
  desses contratos existentes para simular suporte geral.
- Memória: `ailig/memory_model_0_3.py`, `memory_value_program_0_3.py`,
  `structured_memory_ssa_0_4.py` e equivalentes Rust; testes
  `test_memory_primitives_0_4.py` e `test_structured_memory_*`.
  `ailig/spec/MEMORY_PRIMITIVE_CODECS_0_4.md` explicita o limite modelado.
- Build: `ailig/validator-rs/src/project_build_0_1.rs`, `ailig/project_build_0_4.py`
  e `ailig/validator-rs/src/batch_cli.rs`. Executável Rust da toolchain não é
  evidência de compilação nativa de um programa AILIG.
- Hosted: `ailig/hosted_clock_0_4.py`, `hosted_file_0_4.py`, `hosted_create_0_4.py`,
  `hosted_create_provider_0_4.py`, equivalentes Rust e testes dos mesmos nomes.
- IA: `ailig/ai_typed_patch_0_4.py`, `ai_patch_benchmark_0_4.py`,
  `ailig/tests/test_ai_typed_patch_0_4.py`, `ailig/spec/AI_TYPED_PATCH_0_4.md`.
- Pacotes: `ailig/toolchain_bundle_0_4.py`, `test_toolchain_bundle_0_4.py`,
  `.github/workflows/ailig-toolchain-packages.yml`; conformance em
  `.github/workflows/ailig-conformance.yml`.

### Baseline e estado dos gates — retrato de 2026-11-01

Na revisão original inspecionada: 217 schemas, 169 módulos Python `test_*.py`, 162 fontes
Rust em `src`, 175 artefatos classificados, quatro gaps abertos. Núcleo comum
congelado: 141 operações sem efeitos externos. Extensões como reproducible-soft
têm contratos próprios; não ampliar o freeze implicitamente.
Matriz: `c60aed038f4349c0865b58fd6efef14d59980bab8a561b20c7487e4e6cef9a7e`.

CI consultada nesse SHA: cinco de seis workflows passaram. O
[agregador estrutural](https://github.com/RagnorEsper/CDBOS-Parallel/actions/runs/41113359639)
falhou ao baixar um artefato após cinco tentativas; seus cinco shards passaram.
Não demonstra divergência semântica, mas o gate permanece sem aprovação. A
[conformance](https://github.com/RagnorEsper/CDBOS-Parallel/actions/runs/41113359768)
passou. Nova revisão precisa de evidência própria; não herda CI verde.

Revalidação local desta auditoria: matriz/registries aprovados; 47 testes focados
de inventário/perfis, fonte/fluxo, loops, memória, patches e pacote passaram.
Regressão `cogos_lab`: 19 aprovados, quatro skips existentes por dependerem de Linux.
Não foi refeita a suíte integral Rust/Python nem toda a campanha numérica.
Links locais, dez marcos com critérios de saída e cópia histórica byte a byte foram
verificados. São verificações do planejamento/baseline, não promoção da linguagem.

### Verificação histórica na origem — 2026-12-01

O HEAD `c18d646a...` contém **719 operações registradas**, **232 schemas**,
**188 módulos de testes Python**, três gaps semânticos e `promotion_state=blocked`.
A matriz é `f622b5c144b59c03aaaa56c6b4271ab3e88ca02f7dca3e28dd3c95171adaa801`.
O núcleo comum preserva 141 operações. `floating-point` foi promovido como
extensão `reproducible-soft`; `reference-pointer-slice` recebeu um subconjunto
normativo executável, **sem aceite completo de M2**. Permanecem os gaps
`hosted-capability-abi`, `systems-effects` e `ai-graph-patch`.

No HEAD de 2026-11-03, os seis workflows falharam com jobs sem runner/steps.
Em 2026-12-01, o PR #2 identificou desatualização do inventário/referência.
O gerador oficial executou depois no workflow `46650098478`, identificou a
divergência no hash deste roadmap e produziu ambos os artefatos sincronizados.
A revisão documental subsequente preserva o vínculo de hash pelo mesmo gerador.
O estado de aceite atual consta na seção seguinte.

## 3. Marcos por capacidade

**Parcial** indica implementação reaproveitável; **pendente** indica ausência de
entrega integrada demonstrada. **M0–M3 foram aceitos** nas revisões registradas
em [M0](docs/AILIG_M0_ACCEPTANCE.json), [M1](docs/AILIG_M1_ACCEPTANCE.json),
[M2](docs/AILIG_M2_ACCEPTANCE.json) e [M3](docs/AILIG_M3_ACCEPTANCE.json).
A evidência desses aceites pertence às revisões testadas na origem.
Cada revisão no repositório atual precisa de resultados próprios de CI.

### M0 — Referência consolidada e inventário executável — aceito na revisão M0

Incremento de 2026-11-01: [referência consolidada](docs/AILIG_LANGUAGE_REFERENCE.md),
catálogo revisado de 31 grupos e inventário determinístico cobrindo 250 operações e
28 tipos/construtores. Liga fonte/CIR/Python/Rust/testes/contratos a perfis, limites
e lacunas; hashes de texto normalizam CRLF→LF para portabilidade. Verificação e
rejeição de evidência desatualizada/tamper integram a CI. O inventário não promove
semântica nem confunde arquivos de teste com resultados de execução.

[ADR 0008](ailig/adr/0008-initial-systems-target-and-backend-order.md) aceita o alvo
inicial de trabalho `x86_64-unknown-none`, ELF64, e a sequência de backend voltada
a systems/freestanding. O [M3](docs/AILIG_M3_ACCEPTANCE.json) consolidou o contrato de ABI 0.1.
Notas históricas conflitantes foram qualificadas e a tabela de gaps consolidada.
O [registro de aceitação](docs/AILIG_M0_ACCEPTANCE.json)
identifica a revisão avaliada, resultados e estado de fechamento. Ele é um registro
externo dos checks, não uma autoridade semântica nem entrada de seu próprio hash.
Uma atualização posterior restrita ao registro/handoff não muda a revisão da
implementação testada; qualquer mudança inventariada exige nova avaliação.
Os demais marcos têm registros de aceite independentes.

- Mapear recurso → fonte → CIR → executor → backend → perfil → teste → promoção,
  incluindo ausências e documentos históricos. Não contar schemas como execução.
- Registrar ADR do alvo inicial e da revisão da sequência histórica de backends
  Wasm→Linux→freestanding; integrações legadas não viram requisito do alvo final.
- Recuperar evidência aprovada do gate estrutural no HEAD; distinguir falha de
  infraestrutura de falha semântica. Manter a matriz atual reproduzível.

**Saída:** inventário por recurso, ADRs aceitos, referência coerente e gates
aplicáveis aprovados no SHA exato. O candidato é verificável com
`python -m ailig.language_inventory_0_1 --check`; a conclusão exige a evidência
remota do HEAD da implementação, vinculada no registro de aceitação.

### M1 — Expressividade de sistemas na fonte e CIR — aceito na revisão M1

A implementação foi aceita no SHA `abc604f91e4498a43d3317c93f6cea6bf9848866`
com seis workflows e 64 jobs aprovados. A fonte formal é
`docs/AILIG_M1_ACCEPTANCE.json`. Os critérios abaixo descrevem o M1 aceito,
não validam automaticamente o M2 nem o HEAD atual. M0 é pré-requisito atendido
no próprio SHA histórico `286e3dad...`.

- [x] Bits, shifts, remainder, casts e wrapping/saturating: 430 operações inteiras
  novas além das checked, com tipos/overflow/shift explícitos Python/Rust. Fonte
  0.4 e CIR nos quatro perfis; corpus de 1.720 combinações operação/perfil.
- [x] Aliases, estruturas recursivas por indireção e chamadas indiretas: bindings
  de grafos finitos nome+corpo+capacidade, índices tipados, compartilhamento/ciclos,
  e tabelas de 1..64 alvos com assinatura AILIG pura. Identidade por conteúdo
  definida; índices relativos não são ponteiros nativos/provenance de M2.
- [x] Laços/chamadas em fonte/CIR e alternativa expressiva documentada à recursão:
  épocas com estado tipado e pilha explícita de ativações, preservando corpos e
  chamadas acíclicos. Exemplos reais de dois laços aninhados e factorial com
  push/unwind executam em ambos os runtimes. Não há transformação automática de
  funções recursivas nem ABI de pilha nativa; esta é a alternativa permitida no M1.
- [x] Execução contínua: fuel/budgets por época, yield/cancelamento cooperativo,
  checkpoints limitados e falha sem estado parcial. Não há fuel total de vida
  obrigatório ou promessa de decidir terminação. Declarações com efeitos/ABI
  estrangeira são rejeitadas antes de iniciar/retomar uma época.
- [x] Recursos computacionais de M1 em forma IA/CIR e AILIG-G nos quatro perfis,
  com identidades de perfil, formatter idempotente e mapas das posições originais.
  A fonte 0.4 coordena valores/épocas; a fonte legada 0.3 continua pura. Cabeçalho
  de perfil não concede hardware, efeitos externos ou backend nativo.

**Saída local:** corpus positivo/negativo/diferencial de inteiros, grafos ligados,
dispatch e controle duradouro. Análise de CFG/custos iterativa, métricas u64
checadas, casos de 2.048 blocos e chamadas/blocos compostos. Esgotamento de pilha
explícita e overflow preservam o checkpoint anterior. Unsupported falha fechado,
incluindo adapters bounded/standalone/memória temporal sem lowering de grafos/tabelas.

**Aceite:** exige CI dos seis workflows no SHA exato da implementação, inclusive
todos os shards de conformance; registrar evidência no arquivo de aceite antes de
marcar conclusão. Limites de bootstrap permanecem explícitos: grafos <=64 nós,
chamadas possíveis <=64 frames, épocas <=64 passos e limites de bytes/trace/work.
Isso não altera o freeze comum de 141 operações nem entrega um OS. Há 687 operações
registradas, 30 tipos/construtores e 223 schemas; extensões novas são experimentais.

Contratos: SYSTEMS_INTEGER_0_4, SOURCE_ALIAS_0_4, RECURSIVE_GRAPH_0_4,
INDIRECT_CALL_0_4, STRUCTURED_EPOCH_0_4, G_PROFILE_0_4, G_EPOCH_0_4 e
SOURCE_STATE_MACHINES_0_4; ADRs 0009–0019. Genéricos de usuário e closures só
entram por necessidade demonstrada/ADR, não como pré-requisitos automáticos.
Memória real, target ABI/codegen e hardware continuam em M2–M6.

### M2 — Referências, memória e unsafe executáveis — aceito

Integração fonte/CIR, layouts físicos e execução independente Python/Rust
implementadas em G_MEMORY_0_4/MEMORY_EXECUTION_0_4 (ADR0021/0022).
Referências/slices atravessam chamadas/retornos/joins; alocações têm posse
dinâmica, empréstimo/movimento explícito e checagens de escape/alias/unsafe.
Arenas ligadas e buffers emprestados têm fixtures diferenciais.
O [aceite M2](docs/AILIG_M2_ACCEPTANCE.json) vincula os sete critérios ao
SHA `221afbdd`, incluindo CI e pacote instalado no Linux e no Windows.

- Referência/pointer/slice como valores: passagem, retorno, armazenamento,
  subobjetos, offsets, limites, lifetime, escape e aliasing.
- Provenance, largura/espaço de endereço, casts inteiro/endereço, alinhamento,
  inicialização e comportamento de acessos inválidos por perfil.
- Layouts de agregados/variantes, padding, dados estáticos, regiões e contratos
  de alocação/liberação, sem alocador obrigatório.
- Unsafe com obrigações explícitas; rejeitar violações comprováveis sem alegar
  prova de toda precondição sobre hardware ou memória externa.

**Saída:** paridade e negativos de use-after-free, double-free, aliasing, escape,
desalinhamento e casts inválidos; fixtures de estruturas ligadas/buffers emprestados.
Promover `reference-pointer-slice` somente com seus critérios normativos satisfeitos.

### M3 — Alvo, ABI e contrato de lowering — aceito

O [aceite M3](docs/AILIG_M3_ACCEPTANCE.json) vincula o contrato 0.1 para
`x86_64-unknown-none` ao SHA `0b2677d9`, com fixtures independentes de ABI,
layout, ligação e plano de lowering com CIR compilado.

- Escolher por ADR um alvo inicial: arquitetura, endian, tamanhos/alinhamentos,
  calling conventions, registradores, símbolos, relocations e formato de objeto.
- Definir agregados, pilha, dispatch indireto, ligação e interop. ABI não obriga
  compatibilidade com aplicativos legados nem suporte a todo hardware do PC.
- Contrato CIR→backend com configuração, recursos recusados e hashes do target,
  toolchain, lowering e mapa de origem; traps, overflow e panic/abort explícitos.

**Saída:** contrato versionado com fixtures de ABI/layout/chamadas checáveis
independentemente. O backend não pode redefinir a semântica da linguagem.

### M4 — Backend real de código de máquina — aceito para Linux x86-64

O [registro de aceite](docs/AILIG_M4_ACCEPTANCE.json) vincula o candidato
`176cddb` aos nove workflows aprovados e o [PR #2](https://github.com/RagnorEsper/AILIG/pull/2)
foi integrado em `930bc47`. O backend emite ELF64 com aritmética escalar,
chamadas, vinculação tipada de provedor e memória escalar na pilha.
O pacote Linux comprova compilação, ligação e execução fora do checkout.

- Emitir objetos e executáveis AILIG e ligar módulos; backend externo é permitido,
  com versão fixada e lowering auditável.
- Comparar programas compilados com interpretadores: valores, memória, fluxo,
  erros/traps e otimizações. Inspecionar símbolos/imports/relocations/dependências.
- Registrar hashes de fonte/CIR/backend/target/configuração/saída e definir
  reprodutibilidade por alvo, sem confundir repetição de ZIP com compilação correta.

**Saída:** pacote instalado compila/executa fixtures sem interpretar CIR, fora do
checkout; mapa/desassemblagem e conformance verificam as operações emitidas.
Wasm/Component/WASI é trilha opcional de portabilidade, não prova de bare metal.
A revisão da ordem normativa atual exige o ADR de M0.

### M5 — Processador, concorrência e dispositivos — concluído no escopo experimental

O [subconjunto atômico u64](ailig/spec/AILIG_M5_ATOMIC_U64_0_1.md)
já emite instruções x86-64 a partir de fonte e CIR experimental para RAM
coerente. Cobre sequências de uma ou duas células, ordens de memória,
compare-exchange e barreiras. A fixture verifica publicação concorrente,
compare-exchange sob disputa e ordenação SeqCst com operações diretas e
com barreiras entre acessos relaxed. O CIR estruturado suporta as dez
operações atômicas registradas, com emissão nativa para células locais
na pilha. Chamadas internas podem emprestar referências únicas em vários
níveis. O [fluxo com junção](ailig/examples/m5_atomic_flow.ailig) combina
CAS, comparação e aritmética em blocos acíclicos. O backend exige a mesma
origem de cada referência na junção. O pacote Linux testa os dois caminhos
fora do checkout. O [modelo SeqCst](ailig/adr/0025-shared-sc-oracle.md)
enumera intercalações de duas tarefas sobre células da ABI especializada
e compara as observações nativas com os resultados permitidos.
O [modelo x86-64 TSO](ailig/adr/0030-shared-x86-tso.md) cobre filas de escrita, ordens mistas e barreiras no backend especializado.
A [especialização do CIR](ailig/adr/0031-shared-cir.md) preserva a identidade das células em chamadas diretas e saltos incondicionais.
Os [desvios estáticos](ailig/adr/0032-shared-branches.md) verificam a origem das células em todos os caminhos até cada junção.
O [explorador dinâmico](ailig/adr/0033-dynamic-shared.md) avalia desvios dependentes de um resultado atômico por comparação.
O [ADR 0026](ailig/adr/0026-shared-tasks-and-device-traces.md) introduz planos
estruturados de tarefas e simulação de RAM volátil e MMIO em Python e Rust.
O [modelo DMA](ailig/adr/0027-dma-handoff.md) verifica posse, direção e coerência de um buffer simulado.
A [simulação de interrupções](ailig/adr/0028-dma-irq.md) cobre latência, máscara e atendimento por época.
A [arbitragem DMA](ailig/adr/0029-dma-queues.md) ordena interrupções de até oito filas simuladas.
O backend x86-64 emite [desvios aninhados e sucessivos](ailig/adr/0034-nested-shared.md) e [comparações entre duas observações atômicas](ailig/adr/0035-paired-observations.md).
A [seleção de referências emprestadas](ailig/adr/0037-selected-borrows.md) admite múltiplas origens em retornos e junções de funções internas sobre u64.
A [MMU simulada](ailig/adr/0038-mmu-simulation.md) verifica paginação, permissões, invalidação da TLB e falhas de usuário em Python e Rust. A [extensão de plataforma](ailig/spec/AILIG_M5_PLATFORM_0_1.md) emite intrínsecos ELF64 e simula a troca de dois contextos.

- Atomics, fences, ordenação e política de data race; volatile não substitui atomic.
- MMIO/port I/O quando aplicável: larguras, endereços, ordem e efeitos. DMA:
  ownership/coerência/barreiras e layouts do alvo.
- Intrínsecos tipados de registradores/instruções privilegiadas, interrupções,
  traps e operações necessárias à troca de contexto, com convenções explícitas.
- Conforme o alvo: tabelas de páginas/MMU, permissões e transições de privilégio,
  invalidação de TLB/cache, máscaras e frames de exceção/interrupção. Exigir
  expressividade e lowering, não implementar um gerenciador de memória do OS.
- Extensão de alvo sem texto opaco que burle tipos/efeitos/capacidades/auditoria.

**Saída:** testes de ordenação e fixtures de dispositivo/interrupção e operações
de MMU/privilégio com simulação ou emulação, inspeção do código e negativos de
operações ilegais. Declarar limites da evidência de hardware.
Não entregar drivers de produção.

### M6 — Freestanding na toolchain — concluído no ambiente de laboratório

A [imagem de laboratório](ailig/spec/AILIG_M6_IMAGE_0_1.md) integra M4 e M5. O carregador externo observa a saída 84 por INT3 no Linux x86-64.

- Entry/startup, seções/linker, pilha, dados estáticos/inicialização, imagem
  carregável e particularidades/TLS do alvo quando suportados.
- Nenhum OS, GC, scheduler, allocator ou runtime rico obrigatório. Suporte mínimo
  emitido pelo compilador precisa de especificação e auditoria.
- Build e inspeção acessíveis pelo pacote instalado, com diagnóstico estruturado.

**Saída:** fixture mínima em AILIG gera imagem que inicia no ambiente de teste,
emite saída verificável e exercita a fronteira de interrupção/dispositivo suportada.
Inspeção comprova ausência de imports hosted ocultos. Não é entrega de kernel CDBOS.

### M7 — Efeitos e biblioteca de base por perfil — aceito no escopo Flow 0.5

Pode avançar junto de M1–M6; não bloquear freestanding por integração de UI/modelo.
O [fluxo hosted](ailig/spec/AILIG_M7_HOSTED_FLOW_0_4.md) intercala kernels de relógio, leitura e criação aprovada, com quota persistente por importação. O [dialeto Flow 0.5](ailig/spec/AILIG_M7_FLOW_SOURCE_0_5.md) acrescenta fonte textual e biblioteca limitada por perfil. Os [provedores de uso único](ailig/spec/AILIG_M7_RESOURCES_0_5.md) cobrem um processo direto e uma troca TCP limitada. A [verificação independente](ailig/spec/AILIG_M7_VERIFIED_FLOW_0_5.md) cobre compilação e replay Rust. O [host Rust](ailig/spec/AILIG_M7_NATIVE_HOST_0_5.md) executa os cinco efeitos com diário próprio. O [modo protegido](ailig/spec/AILIG_M7_PROTECTED_HOST_0_5.md) separa a aprovação assinada da auditoria da conclusão. O [aceite](docs/AILIG_M7_ACCEPTANCE.json) registra as execuções Linux e Windows da [ABI hospedada](ailig/spec/HOSTED_CAPABILITY_ABI_0_5.md).

- Operações de memória/coleções, utilitários, erros, serialização e interfaces de
  alocação com disponibilidade explícita por perfil.
- Hosted: efeitos tipados intercalados em branches/loops/chamadas, processos e
  rede com ownership/cancelamento/limites, não apenas captura na entrada.
- Consolidar clock/read/create: resultados incertos, quotas entre sessões,
  journal/recuperação e confiança da evidência. Replay não concede autorização.
- Registro em aplicação/IA/UI é integração externa. Se entregue, somente controle
  confiável emite grants; modelo/web/memória recuperada não concedem autoridade.

**Saída:** programas pequenos usam APIs documentadas; testes de negação, revogação,
timeout, falhas e recuperação. Não prometer quota hard/sandbox sem mecanismo e
evidência. Promover `hosted-capability-abi` pelos próprios gates.

### M8 — Desenvolvimento e auditoria nativos para IA — aceite experimental
A projeção auditável está disponível no binário ailig-graph e no pacote Python Linux x86-64.
A [avaliação de reparos](docs/AILIG_M8_CFG.md#avaliação-reproduzível-de-seleção) com candidatos fixos está disponível no pacote Linux x86-64.
O classificador local e o tokenizador BPE foram avaliados em 18 instruções de teste. A avaliação com LLM permanece aberta.

Python e Rust permitem alterar a visibilidade de funções em módulos independentes e provedores vinculados, com verificação de recibos e compatibilidade do consumidor.

A renomeação simultânea de funções privadas em Python e Rust registra a correspondência entre operações antes e depois da edição.
Python e Rust também transferem grupos fechados de funções privadas entre módulos e verificam a correspondência das operações.

A [revisão das edições locais](ailig/adr/0047-local-edit-structure.md) preserva
a estrutura do módulo compilado e os destinos de chamadas em Python e Rust.
A [transação de terminadores](docs/AILIG_M8_CFG.md) cobre múltiplos módulos independentes em memória, com seleção por exemplos do consumidor e dos módulos folha, abstenção, replay e edição de módulos folha com ligação direta e transitiva em Python e Rust. Os aceites de M0 a M7 permanecem nos SHAs originais.

- Patches de CFG, interfaces e múltiplos módulos, identidade em rename/move,
  dependências, transações e rejeição de revisões obsoletas.
- Separar editar/validar/testar/implantar; patch não concede autoridade. CAS
  multiwriter durável é requisito da integração que o utilizar, não deste slice.
- Interface estruturada estável de compilação/testes/diagnóstico e projeção
  auditável com origem/efeitos; editor/LSP é melhoria, não substitui contratos.
- Reparo validado por testes comportamentais, abstenção e reprodução dos
  recibos. Verificar origem e efeitos por meio da [projeção auditável](docs/AILIG_M8_CFG.md#projeção-auditável).

**Saída do M8** — Reproduzir no pacote as tarefas funcionais, diagnósticos,
controles de escopo, projeções e verificações. Publicar evidência auditável.
A comparação entre linguagens e modelos passa para depois do M9 e da revisão
geral. Os pilotos existentes permanecem como registros experimentais.
A promoção de `ai-graph-patch` continua sujeita aos critérios próprios.

### M9 — Independência operacional, conformidade e distribuição — aceite técnico experimental

O [aceite técnico](docs/AILIG_M9_ACCEPTANCE.json) cobre os ZIPs de Linux GNU e Windows MSVC x86-64 da revisão `a50f52f`. A [avaliação externa](docs/AILIG_M9_INDEPENDENCE.md) executou a suíte distribuída sem checkout nos dois sistemas. A comparação cruzada verificou 16 artefatos e 64 respostas. A revisão geral de M0–M9 é a próxima etapa. A publicação permanece bloqueada até a assinatura oficial e a revisão de redistribuição.

O [teste do pacote instalado](docs/AILIG_M9_INDEPENDENCE.md) cobre o ciclo de edição, diagnóstico, build e execução sem fontes. Linux GNU e Windows MSVC passaram sem checkout na revisão 54b924ad. Execução offline Linux aprovada em eaddd086. Medições comparativas cobrem até 194 blocos. Conformidade instalada com 251 transações de inteiros e tipos, 45 casos de memória, 31 verificações de efeitos e, no Linux, 16 casos de concorrência simulada e quatro chamadas ABI escalares. O emissor Linux x86-64 gera funções de registros planos e aninhados com retorno de registro ou opção. Chamadas diretas locais aceitam cadeias lineares de registros. O pacote executa 36 chamadas geradas e 33 chamadas de referência. A CI cruza os dois pacotes e os relatórios de distribuição e detecta mudanças nas importações diretas por executável. O verificador offline confere assinatura Ed25519 destacada e o hash do ZIP por alvo. A CI rastreia importações transitivas nos hosts nativos. A auditoria confere a árvore instalada antes e depois da execução isolada. A revisão inclui mapas de vinculação e sondas de carga de bibliotecas. Outros perfis e alvos exigem evidência própria.

Demonstrar em instalação limpa que o pacote permite criar, compilar,
executar, testar e diagnosticar programas sem checkout do projeto no alvo
declarado. Registrar dependências de execução e de construção separadamente.
A autonomia do compilador e das ferramentas continua nos marcos M10 e M11.

- Differential/fuzz/property tests de backend/perfil/alvo: falhas, memória,
  concorrência, ABI e efeitos. Distribuir conformance completa sem checkout.
- Instalação em ambiente limpo, referência/tutorial/API/migração, matriz de suporte,
  versões/depreciação e dependências explícitas.
- Release com identidade do publicador, assinatura/proveniência, licenças/notices
  e inventário de dependências. Hash de pacote sozinho não autentica o publicador.
- Medir recursos do compilador/validador/código emitido para detectar regressões;
  não prometer desempenho superior sem comparação controlada.

**Saída:** avaliação externa reproduzível e gates de release satisfeitos no SHA
exato. Developer Preview é subconjunto inicial, não prontidão para kernels.
Stable-1.0 exige revisão de segurança/compatibilidade; não é consequência do nome.

### Depois do M9 — preparação da versão 1.0

1. **[Revisão geral M0–M9](docs/AILIG_M0_M9_REVIEW.md).** Aceites conferidos
   e regressões corrigidas. Fixar o SHA da revisão após aprovação da CI em
   Linux e Windows. Preservar os vínculos históricos dos pacotes do M9.
2. **AILIG Benchmark Suite.** Comparar programas equivalentes em AILIG,
   Python, Rust e C nos recursos comuns. Incluir interpretador, compressor,
   banco em memória e máquina virtual. Registrar limitações por perfil.
   Comparar texto, grafo e projeção seletiva, com manutenção em 100 mudanças.
   Fixar modelos, tokenizadores e versões em sessões independentes. Publicar
   acertos, erros, abstenções, regressões, tentativas, tempo, memória e tokens
   de entrada, saída e raciocínio quando disponíveis. Marcar dados ausentes
   e distinguir telemetria de inferência de contagens locais.
3. **Otimização (M10.1).** Após o M10, priorizar gargalos medidos, repetir a mesma suíte e comparar
   com a referência autônoma congelada. Exigir preservação da correção funcional.
4. **Versão 1.0.** Revalidar segurança, compatibilidade, instalação e
   proveniência no SHA candidato. Publicar apenas com os critérios de
   lançamento satisfeitos e as limitações documentadas.

Manter testes funcionais, conformidade, fuzzing e regressão em todas as
etapas. As metas de desempenho são hipóteses experimentais. M10 e M11
permanecem na trilha de autonomia, com as dependências descritas abaixo.

### M10 — Compilador em AILIG e bootstrap reproduzível — em desenvolvimento

O primeiro alvo é Linux x86-64. Preservar a distribuição M9 verificada como
semente, com origem, versão, dependências e hash. A [reconstrução parcial](bootstrap/README.md#reconstrução-parcial-em-linux-x86-64)
abrange seis componentes escalares e duas funções de memória. A reprodução
deste subconjunto ainda usa um host C. O compilador completo depende de Python.

| Etapa | Entrega e critério de saída |
| --- | --- |
| M10-A · Runtime e memória nativa | Controlar alocação, crescimento, limites, cópia, propriedade e liberação de buffers e strings. Testar erros e chamadas Linux. Eliminar a dependência da entrada em layout_output_release. |
| M10-B · Biblioteca básica | Implementar em AILIG texto, conversão numérica, ordenação, JSON, construção de documentos e SHA-256. Comparar os bytes e os hashes com vetores de referência. |
| M10-C · Frontend | Migrar análise léxica e sintática, tipos, diagnósticos e geração de CIR. Retirar layout_validate_tokens e layout_freestanding_source mantendo a aceitação e a rejeição de entradas. |
| M10-D · Backend | Validar CIR, gerar AMD64 e retirar layout_process_cir. Verificar o comportamento dos programas, limites e diagnósticos nos dois caminhos de entrada. |
| M10-E · Bootstrap autônomo | Recompilar o compilador completo com suas próprias fontes em ambiente Linux limpo, auditar a ligação e publicar evidência reproduzível. |

**Etapa ativa** — M10-B. O runtime Linux do M10-A atingiu os critérios de memória e entrada própria. As saídas Linux já usam regiões emprestadas
controladas pelo runtime. A ação 263 dimensiona os [temporários do leitor](bootstrap/README.md#regiões-temporárias-no-linux-x86-64).
A ação 271 controla o crescimento das [tabelas de escopos e registros](bootstrap/README.md#tabelas-de-escopos-e-registros).
As ações 279, 287 e 295 controlam o hash e as colisões. O runtime Linux
percorre a tabela e implementa 11 operações de memória e texto. O leitor completo usa
_start, chamadas de sistema e ligação com -nostdlib. As ações 303, 311 e
319 iniciam o M10-B com cálculo de filhos do heap, dígitos e classes de
bytes. As ações 327 a 351 controlam construção e extração do heap,
grupos de até oito dígitos e aceitação de bytes em campos. A saída
hexadecimal de SHA-256 já usa o mesmo conversor. As ações 359 a 391
selecionam filhos no heap, interpretam formatos internos e fornecem os
prefixos dos cinco campos de resumo da CIR. As ações 399 a 439 calculam a expansão, as rodadas, a soma de
estado e o tamanho preenchido do SHA-256. A ação 447 fornece os 15
fragmentos canônicos dos descritores, interfaces, corpos e módulos.
As ações 455 e 463 fornecem constantes, estado inicial e bytes de
preenchimento. Entradas diretas controlam as operações SHA-256. As palavras das
constantes, expansão e estado persistente usam slot_read/slot_write;
shapermute controla a permutação dos pares. C mantém o percurso de
regiões e rodadas e a coordenação do estado de trabalho. As ações 471 a 503 fornecem 39 formatos de nós escalares,
planejam aridade e referências, selecionam portas e rejeitam bytes
inseguros. A ação 511 fornece 91 formatos de fonte, CIR e assembly
dos recortes de memória e registros M4/M9. A ação 519 planeja os
resultados, portas, efeitos e alocação das operações de memória.
A ação 527 transfere o planejamento de cópia e comprimento do formatador;
a 535 empacota intervalos de assinatura. As ações 11 a 15 de graph.main
controlam cores compactadas e quadros de travessia, acessados por células
AILIG. Células u8/u32 transferem acessos CSR, baldes de escopo,
comprimentos de nomes e bytes de entrada SHA-256 para AILIG. Ações 543/551/559 transferem deslocamentos de nós, avanço entre irmãos e
quadros empacotados da árvore CIR; células u32 armazenam metadados e
bases do emissor. Ações 567–615 transferem planos de tabelas, blocos
de tokens e linhas, validação de AILTOK01 e ordenação dos registros;
metadados de tokens/linhas passam por células AILIG. Continuar
materialização de endereços, percurso e coordenação dos esquemas. Ações
623–663 controlam os programas de emissão de operações e terminadores,
argumentos de desvios, literais e classificação de tokens. Continuar
serialização de parâmetros, funções e blocos: ações 671–719 planejam assinaturas,
vínculos, limites de linhas, programas de blocos e listas e colisões de nomes.
Ações 727–783 transferem os formatos, manifesto de exportações, planos
de pilha, argumentos e programas de emissão AMD64. Ações 791–855 migram schemas, programas de operações e terminadores,
identidade, tipos, portas, despacho e opcodes do validador escalar CIR.
Ações 863–903 migram a coordenação de reconstrução freestanding M4/M9, cabeçalhos,
rotas de memória, layout de registros, máscara de padding e limites de offsets.
A ação 911 e a extensão 519 admitem soma u64 entre valores de memória no
recorte freestanding; cell_add transfere sete atualizações de contadores.
O [gate de composição](bootstrap/README.md#m10-b--propriedade-de-memória-stack)
admite DAGs de até oito blocos por função, três parâmetros internos,
dois loans u64 únicos de entrada, cinco comparações unsigned, branches
e junções com proveniências distintas por caminho. Até quatro funções
com assinaturas (ref,u64), (ref,ref) e (ref,ref,u64), chamadas diretas
borrow sem recursão, retorno u64 na entrada e ref/u64 nas auxiliares.
A ação 927 substitui origens de resultados por argumentos reais;
máscaras locais preservam distinção por caminho, máscaras globais
resumem as origens possíveis nos retornos. Rejeitar aliases mesmo com
nomes SSA distintos em chamadas/arestas. A ação 511 fornece os
formatos 141–146; const.value u64 também é executável no recorte.
cell_mark é o 13º auxiliar compilado: migra marcação condicional do
descritor e incremento do contador, com retorno interno de referência.
A alocação própria stack de células u64 em DAGs agora é executável:
prova de propriedade, revogação, aliases e não escape em todos os
retornos; cinco identidades de armazenamento por função e 510 slots
totais. borrowed_owned, borrowed_owned_call e borrowed_owned_branch
passam o gate. O bloqueio passa a borrowed_heap (CIR válido, exige
contrato de alocador/capability). Ciclos seguem proibidos no CIR 0.4;
desdobramento fixo funciona. Próximo: heap/capabilities, portas e
evolução versionada da iteração dinâmica; depois percursos gerais
de extração e materialização. Três importações C permanecem.
O [gate de leitura de bytes](bootstrap/README.md#m10-b--leitura-de-bytes-e-dependências-do-host)
promove arrays u8 de extensão fixa com índice verificado, widening
u8→u64 e operações escalares compostas. word_read e word_read8 são
os 14º e 15º auxiliares, usados na decodificação AILTOK01 e no
empacotamento de palavras de tokens/CIR/extração freestanding.
A importação de cada uma das três rotinas só será eliminada quando
a implementação nativa cobrir o percurso integral, não por mudança
do nome da chamada. O recorte byte_span agora passa os cinco modos
nativos e span_read/span_write (16º e 17º helpers) usam a extensão
runtime nas caudas da palavra e na normalização do texto. Leitura
e escrita de uma referência derivada com bounds, null e overflow,
sem alterar CIR 0.4. Heap v1 resolve borrowed_heap e suas composições com células u64,
grant explícito, até cinco sítios e provedor Linux real. O executor
limitado de bytes v1 resolve a normalização CRLF do percurso
freestanding com regra AILIG e fuel. O gate integral de composição
agora passa. O runtime regional v1 implementa resize com grant,
geração e empréstimos exclusivos; tabelas, buffers temporários e
scratch DFS usam o serviço. Runners scalar_until e byte_prefix
executam ações AILIG 271/119/127 no crescimento de tabelas e
scanner CIR. Permanecem o lowering de regiões proprietárias na
linguagem, iteração com estado de memória composto e os três
percursos completos. Ver [contratos nativos](bootstrap/native-runtime-contracts.md).
A máquina de palavras v1 executa planos AILIG finitos com 16
registradores privados e grants de regiões u32/u64. A ação 16
contém validação CSR e DFS. V2 amplia o executor com RESIZE/COUNT,
regiões próprias privadas, grant de realocação e liberação automática.
A ação 17 aloca cores compactadas e cresce a pilha DFS sob demanda;
a ação 22 percorre raízes implícitas. Ações 18/19/20 materializam CSR
de máscaras e ação 21 preenche intervalos de offsets. Os três
layout_* usam partes destes planos, sem eliminar suas importações C.
V3 incorpora PUBLISH, transferência explícita de um owner e leitura
LE32 delimitada de bytes. A ação 23 valida AILTOK01, materializa
índice por offsets e limites de linha, e publica a região; o leitor
estático empresta o texto original e usa views no armazenamento
transferido. O decoder externo conserva o contrato de cópia.
A ação 25 materializa a árvore JSON CIR em AILIG, usando
READ_PREFIX, índices, pilha própria, crescimento e publicação do
owner; ação 26 normaliza o delimitador na ordenação de chaves.
O caminho Linux não executa mais o laço C do parser. O controle
portátil é preservado. O índice permanece em registros compactos de
24 bytes; ação 28 governa lookup/schema por offsets e PAIR_PREFIX
delimita comparação de bytes. Ação 29 reorganiza o índice de símbolos
em AILIG, preservando publicação transacional e controle portátil.
Ação 33 migra busca individual de símbolos, incluindo hash, colisões
e comparação binária; ação 35 materializa slot e publica bucket.
Ação 39 migra prologue/links dos tokens, com classificação 38 e
regra 615. Ações 40–42 materializam metadados de linhas e
normalizam eventos por índices; ação 44 executa a agenda do módulo
e de funções, com sentinela de rejeição após prefixo de requests.
Ação 51 interpreta assinaturas via declaration.signature, incluindo
ordenação de nomes, capacidades e sintaxe de bloco. Ação 52 materializa
registros de parâmetros de 112 bytes; ação 53 valida literais por
value.main. C concede regions e publica os registros persistentes via
records_put, executa validate_block/layout_flow e coordena grafo,
owners e views. Próxima frente: resolução/validação de operandos,
operações pontuadas, terminadores, proveniência, emissão e lowering
geral de efeitos tipados na CIR. Os descritores e registros temporários
adicionam storage limitado; otimização em M10.1.
Evidência bootstrap/native-signature-plans.txt.

**Atualização de 28/12/2026 — corpos, fluxo, pré-emissão e capacidade.**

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

**Atualização de 28/12/2026 — topologia dinâmica e transições de proveniência.**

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

**Atualização de 28/12/2026 — junções de proveniência e agenda de emissão nativa.**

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

Não declarar imports zero antes da ligação sem scopes.c.
Sem novas medições de desempenho durante a migração M10; a otimização profunda
do SHA-256 e demais caminhos fica no M10.1. cell_read/cell_write leem e gravam valores de escopo, tipos de parâmetros,
resultados e intervalos de assinatura, quadros e cores. A reorganização, busca e inserção agora são planos AILIG;
a aquisição, publicação de contadores e coordenação permanecem no host. A [auditoria de símbolos](bootstrap/native-output-host.txt)
mede o que falta na ligação. A redução de símbolos isoladamente não comprova
independência. Verificar também os objetos efetivamente ligados, as bibliotecas,
o ponto de entrada e as ferramentas usadas durante a reconstrução.

**Aceite** — Compilar o estágio 1 com a semente registrada. Usar cada estágio
para produzir o seguinte, repetindo a cadeia em duas construções limpas.
Exigir igualdade byte a byte dos estágios 2 e 3 nas duas séries. Publicar
fontes, comandos, hashes e resultados de conformidade. A reconstrução após a
semente deve dispensar C, libc, Python e Rust. Manter implementações externas
como oráculos opcionais. Registrar uma reprodução independente por terceiros
antes do aceite final. Montador e linker externos declarados e versionados
podem permanecer até o M11.

### M10.1 — Otimização do compilador autônomo — planejado

Decisão de 26/12/2026. Concluir M10-A a M10-E antes da otimização
profunda. Durante M10, permitir simplificações locais necessárias à
migração, correção de regressões impeditivas e redução de chamadas
redundantes diretamente relacionadas à autonomia. Registrar gargalos
sem transformar o M10 em uma campanha de desempenho. M11 mantém seu
escopo de infraestrutura e sua dependência técnica do M10.

Após o aceite técnico do M10, congelar a primeira versão autônoma e
usar o assembly de GCC e LLVM como referência de geração de código.
Comparar programas semanticamente equivalentes, com mesma entrada,
alvo, condições de execução e opções documentadas. Priorizar:

1. Análise do assembly, perfil de execução, instruções, chamadas,
   cargas e armazenamentos na pilha e tamanho do código.
2. Alocação de registradores, eliminação de cópias e operações
   redundantes, propagação de constantes e inlining.
3. Otimização dos blocos e laços, seleção de instruções e reconhecimento
   de padrões de rotação, operações aritméticas e de memória.
4. Vetorização e extensões específicas da CPU, como SHA-NI, com caminhos
   escalares equivalentes, seleção explícita de capacidades e testes.

Preservar semântica, limites, erros, determinismo e rastreabilidade.
Nenhuma otimização pode enfraquecer verificações exigidas pelo perfil.
GCC e LLVM são referências opcionais de desenvolvimento e medição,
sem dependência operacional na cadeia autônoma.

**Saída** — Comparar o mesmo corpus antes e depois, registrar código
emitido, tempo de compilação, execução, memória e variação entre
amostras. Repetir a conformidade e as reconstruções. Investigar
regressões e documentar ganhos comprovados e limites. O objetivo
é competitividade técnica, sem prometer superioridade universal.

### M11 — Infraestrutura autossuficiente — planejado

Depende do M10. Implementar em AILIG as ferramentas da cadeia de produção.

- Emitir instruções diretamente ou por montador próprio e ligar objetos com
  linker próprio. Validar símbolos, realocações, seções e erros de ligação.
- Resolver pacotes com versões fixadas, integridade verificável e instalação
  offline a partir de um conjunto local de dependências.
- Entregar depurador com mapas de origem, pontos de parada e inspeção de estado,
  além das ferramentas de formatação, testes e inspeção.
- Estender a compilação cruzada a pelo menos duas arquiteturas, documentando
  ABI, perfis, dependências externas e limites de cada alvo.

**Saída** — Em instalação limpa, reconstruir a cadeia com a versão anterior,
resolver pacotes, compilar, ligar, executar e depurar programas de referência.
Repetir a conformidade em cada arquitetura, com execução nativa ou emulada
identificada. Publicar os registros de dependências e verificar que o fluxo
dispensa compilador, montador, linker e gerenciador de pacotes de terceiros.
Documentar requisitos de sistema, firmware e emuladores separadamente.

## 4. Sequência prática e relação com os dois gaps ativos

1. M0–M3 aceitos nos SHAs de origem registrados.
2. M4 → M5 → M6: geração de código, baixo nível e freestanding.
3. M7–M9: biblioteca por perfil, desenvolvimento assistido por IA e distribuição estável.
4. Trilha prioritária de autonomia M10 — recompilação em AILIG.
5. M10.1 após o M10 — AILIG Benchmark Suite, otimização profunda e revalidação. M11 entrega ferramentas próprias. A versão 1.0 mantém seus critérios de lançamento.
6. [Reprodução independente por terceiros](project_memory/ROADMAP.md#6-reprodução-independente-por-terceiros) — obrigatória para declarar o projeto concluído, sem bloquear as etapas intermediárias.

A base M4 foi integrada na `main`. O PR #3 integrou a cobertura
experimental de sincronização nativa no M5.

O [aceite do M5](docs/AILIG_M5_ACCEPTANCE.json) registra o commit testado no PR #5. O [aceite do M6](docs/AILIG_M6_ACCEPTANCE.json) cobre startup, ligação e imagem freestanding no ambiente de laboratório. O M7 tem aceite limitado ao Flow 0.5. O [aceite experimental do M8](docs/AILIG_M8_ACCEPTANCE.json) cobre grafos puros no Linux x86-64. O M9 tem aceite técnico experimental para os dois pacotes registrados. A distribuição pública mantém seus próprios critérios.

| Gap canônico | Marcos relacionados | Obrigações além do gap |
|---|---|---|
| `reference-pointer-slice` (subconjunto já promovido; não é gap ativo) | M2–M4 | Pilha escalar nativa validada no M4. Lowering geral e proveniência física pendentes |
| `systems-effects` | M3/M5 | Generalização do subconjunto M5, validação física e inicialização além do laboratório M6 |
| `hosted-capability-abi` (promovido apenas em Flow 0.5) | M7 | Distribuição/confiabilidade; integração de aplicação separada |
| `ai-graph-patch` | M8 | Ferramentas auditáveis no M8. Comparação com modelos após revisão geral |

Fechar os dois gaps restantes não conclui automaticamente a linguagem. A matriz permanece
autoridade sobre seus gaps; este plano não os renomeia nem os promove.

## 5. Regra de conclusão e manutenção

Cada fatia exige contrato versionado, representação tipada, implementação, testes
positivos/negativos e evidência por perfil/alvo. Preservar freeze ou seguir política
de evolução. Python/Rust devem concordar no subconjunto interpretável; hardware e
concorrência precisam também de evidência específica. Não alegar prova geral sobre
programas arbitrários, unsafe ou hardware externo.

Manter poucos incrementos em progresso com gate explícito por PR. Não estabelecer
prazos sem capacidade medida. Atualizar este plano/handoff quando capacidades
mudarem; separar histórico e evitar schemas que apenas declarem progresso.
Documentação ou contagem de arquivos não conclui marcos.

O objetivo é atingido quando a implementação distribuída permite expressar,
compilar e verificar os padrões necessários a kernels, drivers e aplicações nos
alvos declarados, sem lacunas essenciais obrigatoriamente delegadas a outra
linguagem. Fixtures de memória, dispatch, concorrência, boot e dispositivo são
evidências; o sistema operacional completo é um projeto consumidor da AILIG.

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
incluindo mapeamento de falhas e revogação da saída. C executa os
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
dos resultados, inclusive revogação. O plano de bytes controla igualdade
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
