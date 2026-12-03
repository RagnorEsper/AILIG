## Four-profile compatibility freeze — 2026-10-09

The post-promotion roadmap now has a machine-readable freeze for the shared semantic
subset of `pure`, `hosted`, `systems`, and `freestanding`.

The design intentionally distinguishes:

- features declared as compatible with a profile;
- features actually frozen for the Developer Preview.

The frozen core is the union of structured CIR 0.3 block and terminator admission
sets, totaling 141 effect-free operations, over the already-proven fixed-width and
algebraic/bounded value subset.

Hosted capabilities, systems effects, references/pointers/slices, char, floating
point and freestanding backend contracts remain independently gated. This preserves
fail-closed semantics while giving the four profiles one explicit compatibility
baseline.

## Estado consolidado após integração ao main — 2026-10-09

O ciclo de pesquisa/engenharia que levou fixed-width integers, batch transactions e
hardening de CI ao `main` foi concluído pelo PR #60 no merge commit
`c374be3371a4d1b68ee3e24cb1adefdf23d02751`.

A principal decisão operacional desse ciclo é permanente até revisão explícita:
conformance distribuído é parte da arquitetura de evidência. O pipeline congela o
inventário de módulos, reutiliza binários Rust por SO, executa 16 shards Python por SO
e valida cobertura total em gates agregados. Essa estrutura substitui a execução
monolítica que sofreu shutdown de runner/exit 143.

A pesquisa futura deve partir da linha `agent/ailig-next-20261009` e concentrar-se
nos 7 gaps normativos ainda registrados. Cada promoção semântica deve reduzir a matriz
de forma demonstrável e manter compatibilidade com os gates exact-head atuais.

## Atualização operacional — promoção segura ao main (2026-10-08)

A consolidação fixed-width + batch entrou em fase de promoção, sem expansão semântica.
A auditoria mostrou `main` como ancestral direto, 148 commits atrás e sem divergência.
Antes da integração final, a cobertura batch CLI foi tornada não-opcional quando o
binário Rust já existe e os gates Rust foram fixados em toolchain 1.99.0.

A promoção será feita por PR dedicado contra `main`, porque quatro gates críticos
são acionados por `pull_request`. O merge só é elegível após 5/5 exact-head green e
deve preservar a história com merge commit. Depois dessa promoção, o roadmap volta
aos sete gaps normativos restantes, sem reinterpretar a integração em `main` como
conclusão da Developer Preview.

# AILIG — pesquisa, arquitetura e roadmap de engenharia

## Atualizacao operacional — 2026-10-05

R1 possui baseline fixed-width aceita em `d182bf93571e...` e sete gaps semanticos
restantes. Antes de abrir novo gap, o caminho critico e concluir a otimizacao de
conformance Rust por batching sem alterar semantica. A matriz normativa foi atualizada
para refletir os novos testes; o candidate so avanca se os receipts/hashes singular e
batch forem equivalentes e todos os gates reais permanecerem verdes.

Apos esse gate, a selecao volta a ser dirigida pela matriz normativa: tipos declarados
restantes, freeze de perfis, capabilities hosted/systems e Graph/Patch AI-first.


Status: arquitetura mantida; roadmap rebaseado sobre a implementação real.

Data-base desta revisão: 2026-08-08.

Repositório ativo: `gitdevia05/CDBOS-Parallel`.

Baseline original examinada: commit `cc8ea71d847133e85db06a945968aab47ad7276b`; desenvolvimento ativo rebaseado continuamente por evidência.

## 1. Conclusão executiva

O desenho fundamental do AILIG continua correto e não deve ser refeito do zero:

- uma forma humana, `AILIG-G`;
- uma forma estruturada para IA, `AILIG-Graph/Patch`;
- um IR canônico próprio, `AILIG-CIR`, como autoridade semântica;
- perfis explícitos `pure`, `hosted`, `systems` e `freestanding`;
- tipos, efeitos, capacidades, contratos, diagnósticos e evidências verificáveis;
- separação entre plano cognitivo probabilístico e plano de execução determinístico;
- backends substituíveis, sem transformar LLVM, MLIR, WebAssembly ou um sistema
  operacional existente na definição da linguagem.

O roadmap anterior, porém, não representa mais o estágio real do projeto. Ele ainda
tratava CIR, AILIG-G, tooling e runtime hospedado como trabalho futuro, embora grande
parte desse bootstrap já exista. Também usava datas longas até 2032 sem ligar cada
período a critérios objetivos de saída.

Esta revisão substitui o calendário rígido por marcos de capacidade. Um marco só é
concluído quando produz especificação normativa, implementação, conformance,
evidência reproduzível, documentação e pelo menos um uso real. Quantidade de arquivos,
schemas ou testes isoladamente não conta como maturidade da linguagem.

Decisão principal: o caminho crítico agora é transformar o protótipo semanticamente
rico em uma linguagem pequena, coerente, instalável e utilizável por terceiros. Kernel,
sistema de arquivos próprio, IA local e compatibilidade legado permanecem objetivos
do CDBOS, mas não devem desviar recursos do Developer Preview do AILIG.

## 2. Como esta revisão foi produzida

### 2.1 Fontes internas de verdade

A avaliação cruzou o código e as evidências atuais, principalmente:

- `ailig/README.md`;
- `ailig/spec/AILIG_DEVELOPER_PREVIEW_GATES.md`;
- `ailig/spec/CIR_PROMOTION_POLICY_0_2.md`;
- `ailig/spec/AILIG_PROFILE_ARCHITECTURE_0_2.md`;
- `ailig/spec/MEMORY_STATEFUL_PROGRAM_0_4.md`;
- `docs/AILIG_HOSTED_READINESS.md`;
- `docs/AILIG_HOSTED_RELEASE.md`;
- registries, schemas, corpora, validadores Python/Rust e histórico Git.

A ordem de autoridade para declarar progresso passa a ser:

1. artefato executável e sua evidência vinculada a commit e hashes;
2. gate de conformance reproduzível;
3. implementação e testes;
4. especificação normativa versionada;
5. documentação de estado;
6. roadmap.

O roadmap nunca pode promover um recurso apenas porque seu documento foi escrito.

### 2.2 Pesquisa externa

A revisão considerou tecnologias atuais apenas quando elas melhoram uma decisão
concreta do AILIG. Projetos externos são referências e componentes substituíveis;
nenhum deles passa a ser dono da semântica do AILIG.

As conclusões e fontes primárias estão registradas nas seções 5 e 14.

## 3. Estado real do AILIG na baseline

### 3.1 O que já existe

| Área | Evidência atual | Maturidade honesta |
|---|---|---|
| AILIG-G | parser, formatter, source map, roundtrip, funções tipadas e controle estruturado | protótipo utilizável, sintaxe ainda incompleta |
| CIR | versões pure/typed/structured/memory/stateful até 0.4 | implementação ampla, sem congelamento normativo |
| Semântica | inteiros, booleanos, chamadas, blocos, branches, memória limitada e estado temporal | forte para o corpus atual, linguagem geral incompleta |
| Memória | regiões, loans, layouts, bounds, alinhamento, capacidades, revogação, reuse e joins path-sensitive | base experimental de systems, ainda não modelo final |
| Validadores | implementações Python e Rust, paridade diferencial, rejeição fail-closed e fuzzing | bootstrap robusto, mas ainda não dois TCBs verdadeiramente independentes |
| CLI | `new`, `check`, `run`, `test`, `fmt`, `build`, lock, instalação e execução de pacotes | vertical slice funcional |
| Projetos | manifestos, módulos, imports, visibilidade, lockfile e dependências transitivas | funcional no subconjunto atual |
| Hosted | vertical slice M1-M7 com readiness e release gate | baseline de regressão pronta; não equivale ao perfil hosted completo |
| Evidência | journals, hashes, replay/recovery, suites positivas, negativas e diferenciais | ponto forte do projeto |
| Backends | interpretadores/bootstrap Python e Rust | faltam backend portátil e backend nativo distribuíveis |
| IA nativa | contratos e várias estruturas auxiliares | falta o protocolo Graph/Patch canônico e sua avaliação com modelos |
| Distribuição | tooling interno e CI Windows/Linux | falta instalação pública suportada, release assinada e conformance externa |

### 3.2 Medidas da baseline

Na revisão de 2026-08-08, o diretório `ailig/` contém aproximadamente:

- 967 arquivos;
- 197 schemas JSON;
- 159 arquivos de especificação;
- 136 módulos de teste Python;
- 152 fontes Rust;
- apenas quatro programas em `ailig/examples/`.

As linhas de validação mais fortes já demonstradas incluem:

- suíte Python completa com 584 testes na baseline endurecida;
- `cargo test --all-targets` com 99 testes Rust aprovados nesta revisão;
- gate de roundtrip canônico com 10.000 casos;
- fuzzing diferencial pure com 10.000 casos;
- fuzzing diferencial estruturado com 5.000 casos;
- CI relevante em Windows e Ubuntu;
- vertical slice hosted com evidência de readiness reproduzível.

Esses números provam uma base séria, mas também revelam desequilíbrio: há muito mais
artefatos internos que exemplos e programas reais. O próximo avanço não deve ser
medido pela criação de mais schemas pequenos, e sim por cobertura semântica,
compatibilidade, backends, programas úteis e adoção externa.

### 3.3 Bloqueadores já reconhecidos pelo próprio projeto

O gate de promoção do CIR continua corretamente `blocked`. Entre os bloqueadores
reais estão:

- semântica normativa ainda não congelada para os quatro perfis;
- tipos gerais incompletos: records, tagged unions, arrays, bytes e strings;
- `Result` e propagação de erros ainda não fechados;
- fronteira `unsafe`, FFI/ABI, atomics, volatile e MMIO incompletos;
- backend portátil e backend Linux nativo ausentes;
- representação AI-first lossless ainda não concluída;
- distribuição, tutorial, referência e conformance de terceiros incompletos;
- corpus semântico manual ainda abaixo do gate de promoção existente.

## 4. Comparação com o roadmap anterior

### 4.1 Decisões que permanecem válidas

- CIR próprio e canônico.
- Forma humana e forma para IA como projeções da mesma semântica.
- Validação fail-closed antes de execução.
- Efeitos e capacidades explícitos.
- Execução transacional, com budget, journal, rollback e evidência.
- Perfis progressivos em vez de uma linguagem monolítica sem limites.
- Bootstrap com linguagens existentes até ser seguro auto-hospedar.
- Kernel somente depois de semântica, toolchain e freestanding verificáveis.

### 4.2 Partes desatualizadas

- Etapas 0 a 4 descreviam como futuras várias funções já implementadas.
- O hosted vertical slice aparecia como meta distante, embora já esteja `ready` como
  regressão limitada.
- O plano atribuía anos a tarefas sem gate mensurável e sem considerar trabalho
  paralelo ou replanejamento por evidência.
- O estado dizia apenas "bootstrap Python/Rust em desenvolvimento", omitindo CIR
  estruturado/stateful, CLI, projetos, pacotes, fuzzing e readiness hospedado.
- O plano não controlava proliferação de especificações e schemas.
- O primeiro backend portátil não estava decidido com precisão.
- Não havia uma política forte de migração de IR e registries.
- Evidência de compilação não precisava estar vinculada ao hash exato da semântica,
  do backend e das regras de lowering.

### 4.3 Correção de rumo

O projeto não volta ao começo. Ele consolida o que existe, aposenta duplicações e
fecha uma fatia pública completa. O próximo alvo é um Developer Preview que permita a
outro programador ou agente instalar o AILIG, criar uma calculadora, executar testes,
compilar para um backend portátil e compreender qualquer falha sem conhecer scripts
internos do repositório.

## 5. Atualização tecnológica e decisões adotadas

### 5.1 IR versionado e dialetos introspectáveis

Inspiração: formato de bytecode e IRDL do MLIR.

Decisão para o AILIG:

- preservar `AILIG-CIR` como IR normativo próprio;
- dar versões independentes a formato, operação, tipo, perfil e dialeto;
- exigir uma cadeia explícita de upgrades e, quando declarados, downgrades suportados;
- incorporar no artefato os hashes dos registries usados;
- manter corpus de compatibilidade para abrir artefatos antigos;
- tornar definições de operações e tipos introspectáveis, gerando schemas,
  documentação e parte dos validadores a partir de uma fonte única;
- nunca ignorar incompatibilidade: ela deve produzir diagnóstico
  estruturado e determinístico.

Não adotado: reescrever o núcleo do AILIG como dialeto MLIR. Isso terceirizaria parte
da autoridade semântica e aumentaria o TCB antes de o idioma estabilizar.

### 5.2 Backend portátil: WebAssembly Component Model e WASI

O primeiro backend portátil será baseado em WebAssembly Components, com adaptação
explícita entre capacidades AILIG e interfaces WASI. A evolução assíncrona do modelo
de componentes oferece `future`, `stream` e funções assíncronas, mas permanece um alvo
externo versionado, não a semântica normativa do AILIG.

Ordem de implementação:

1. subconjunto `pure` determinístico;
2. componentes hosted síncronos e capability-scoped;
3. cancelamento, deadlines, streams, backpressure e budgets explícitos;
4. compatibilidade Windows/Linux pelo mesmo pacote de conformance.

O adapter WASI deve ser substituível. Mudança no padrão externo não pode alterar o
significado de um programa AILIG já versionado.

### 5.3 Backend nativo e validação de tradução

Testes diferenciais continuam obrigatórios, mas compiladores exigem uma camada além.
Alive2, Cranelift/ISLE e os incidentes recentes do Wasmtime reforçam duas lições:

- lowering declarativo facilita verificação e geração de contraexemplos;
- uma prova ou modelo desatualizado não protege o código atual.

Decisão:

- Cranelift é o primeiro candidato para backend Linux nativo por ter IR simples,
  compilação rápida, lowering declarativo e ecossistema de verificação;
- LLVM pode ser um backend otimizado posterior, nunca o primeiro requisito de uso;
- cada resultado de validação deve conter hashes do CIR, das regras de lowering, do
  backend, do target e do binário produzido;
- equivalência deve combinar interpretador de referência, execução diferencial,
  fuzzing, validação de tradução e, para fragmentos suportados, prova SMT;
- falha ou ausência de validação em perfil protegido impede release daquele artefato.

Alive2 pode validar fragmentos LLVM compatíveis, mas não é prova universal e não será
tratado como tal.

### 5.4 Descrição de targets e capacidades de hardware

Sail demonstra uma forma prática de especificar ISAs com tipos dependentes leves,
emuladores executáveis, geração de testes e integração com provadores. Na fase
systems/freestanding, o AILIG deve consumir descrições de target derivadas de fontes
formais como Sail quando existirem, em vez de duplicar manualmente a ISA.

CHERI é a principal inspiração para referências com bounds, permissões,
compartimentalização e revogação. A semântica de capacidades do AILIG continuará
funcionando em hardware comum; targets CHERI poderão reforçá-la no futuro. Nenhum
draft CHERI deve virar dependência obrigatória do Developer Preview.

### 5.5 Formato binário determinístico

JSON canônico permanece o formato de bootstrap auditável. Depois do congelamento
semântico, será prototipado `AILIG-CIR Binary` sobre CBOR deterministicamente codificado
conforme RFC 8949, com CDDL/schema, limites de recursos e vetores byte a byte.

Regras:

- o conteúdo semântico, não a representação acidental, define identidade;
- JSON e binário devem roundtripar para o mesmo hash semântico;
- assinatura cobre bytes e identidade semântica, evitando substituição de encoding;
- o binário só é promovido quando duas implementações independentes produzem os
  mesmos vetores e rejeitam entradas não canônicas.

Não adotado agora: substituir JSON imediatamente ou criar um formato binário próprio
antes de estabilizar tipos e versionamento.

### 5.6 Interface nativa para IA

AILIG-Graph/Patch continua sendo a interface principal para modelos. Structured
generation, como XGrammar, reduz saídas sintaticamente inválidas, mas não substitui
o validador semântico.

O protocolo deve oferecer:

- IDs estáveis e content-addressed para nós imutáveis;
- patches locais tipados com precondições e conjunto de leitura/escrita;
- resposta de conflito rebaseável;
- intent, contratos, custo, risco, capacidades e evidência em campos separados;
- transação `plan -> validate -> simulate -> authorize -> commit -> verify`;
- reparo limitado por budget, sem loop infinito de tentativa;
- benchmark de tokens, taxa de patch válido e taxa de reparo por modelo;
- projeção bidirecional lossless entre AILIG-G, Graph/Patch e CIR.

MCP será um adapter versionado para expor compilador, diagnostics, conformance e
runtime a agentes atuais. MCP não entra no núcleo semântico e nenhuma tool call é
autorizada apenas porque um modelo a produziu.

### 5.7 Proveniência e distribuição

Releases públicas devem usar padrões existentes:

- atestações in-toto;
- provenance SLSA 1.2;
- assinatura e material de verificação em Sigstore Bundle;
- lockfile com hashes e dependências resolvidas;
- SBOM e licença dos componentes;
- build reproduzível em runners independentes.

Alvos progressivos:

- Alpha: SLSA Build L1 e verificação offline do bundle;
- Developer Preview: Build L2 em plataforma hospedada e política de identidade;
- release estável: buscar Build L3 e rebuild corroborado quando a infraestrutura
  permitir.

## 6. Arquitetura-alvo consolidada

```text
Humano -> AILIG-G -----> typed AST -------------------------+
                                                             |
IA -> AILIG-Graph/Patch -> patch validator -> typed AST -----+-> AILIG-CIR
                                                                    |
                       +--------------------------------------------+
                       |
                       +-> reference interpreter + trace/evidence
                       +-> Wasm Component/WASI adapter
                       +-> native backend (Cranelift; LLVM posterior)
                       +-> freestanding ELF / kernel target
```

Em todas as rotas:

- tipos, efeitos, capacidades e budgets são estáticos quando possível;
- validação dinâmica é fail-closed;
- transformações registram origem, versão e hash;
- execução privilegiada exige autoridade externa explícita;
- o modelo cognitivo sugere ações, mas não altera a autoridade do plano determinístico.

### 6.1 Perfis normativos

`pure`:

- sem I/O, relógio, aleatoriedade ou estado externo;
- primeira semântica a congelar e primeira a chegar aos backends.

`hosted`:

- arquivos, processos, relógio e rede somente por capacidades;
- contratos de cancelamento, deadline, quota e replay quando aplicável.

`systems`:

- layout, regiões, referências, alocação, FFI/ABI, atomics, volatile e MMIO;
- `unsafe` lexicalmente visível, limitado e auditável.

`freestanding`:

- startup, panic, allocator, linker sections e target explícitos;
- nenhuma dependência implícita de libc ou de sistema operacional.

### 6.2 Bootstrap e auto-hospedagem

Python e Rust são andaimes, não o destino da linguagem:

- Python permanece ferramenta de referência, geração e inspeção enquanto for útil;
- Rust permanece candidato a toolchain de produção bootstrap;
- componentes são reescritos em AILIG somente após o subconjunto necessário estar
  congelado e possuir equivalência diferencial;
- a remoção de um componente bootstrap só ocorre após dois ciclos de release sem
  perda de compatibilidade ou cobertura.

## 7. Roadmap refeito por marcos verificáveis

As durações são faixas de planejamento para uma equipe pequena, não datas prometidas.
Um marco pode levar mais tempo; nenhum pode ser pulado por pressão de calendário.

### R0 — Rebaseline e verdade operacional

Estado: concluído por esta revisão.

Saídas:

- roadmap comparado com código e evidências reais;
- arquitetura preservada e cronograma antigo aposentado;
- bloqueadores do Developer Preview tornados caminho crítico;
- política explícita contra progresso apenas documental.

### R1 — Semantic Freeze Candidate

Estimativa: 8 a 16 semanas de foco.

Objetivo: obter um núcleo `pure` pequeno, fechado, versionável e implementável sem
ler o código dos validadores existentes.

Entregas:

- semântica normativa de tipos, avaliação, inteiros, erros e efeitos;
- records, tagged unions, arrays, bytes, strings e `Result` no CIR e AILIG-G;
- reconciliação das linhas 0.2, 0.3 e 0.4 em uma matriz de compatibilidade;
- registries independentes de implementação e política de upgrade;
- classificação dos 161 artefatos normativos inventariados como `normative`,
  `informative`, `superseded` ou `experimental`;
- geração de schemas e docs a partir de definições únicas onde for possível;
- corpus mínimo de 100 programas semanticamente distintos, revisados manualmente;
- corpus negativo por regra normativa e limites de recurso.

Gate de saída:

- promoção do CIR deixa de estar `blocked` sem exceções manuais;
- Python/Rust concordam em artefatos, diagnostics, traces e execução;
- uma implementação limpa consegue ser construída apenas pela especificação;
- 10.000 casos seeded, fuzzing diferencial e roundtrip continuam verdes;
- nenhuma especificação normativa nova entra sem vetor de conformance executável.

### R2 — Linguagem e toolchain Alpha para desenvolvedores

Dependência: R1.

Estimativa: 8 a 16 semanas.

Objetivo: tornar o AILIG realmente programável, não apenas validável.

Entregas:

- uma única CLI pública sem scripts manuais internos;
- instalação de um comando em Linux suportado e pacote Windows de desenvolvimento;
- diagnostics com span, código, causa, correção e documentação;
- referência da linguagem, tutorial, cookbook e guia de migração;
- pelo menos 25 exemplos reais cobrindo cálculo, estruturas de dados, módulos,
  erros, arquivos capability-scoped e testes;
- LSP mínimo: diagnostics, hover, go-to-definition e formatting;
- packages versionados, checksums, lockfile e cache determinístico;
- suíte de conformance consumível fora do monorepo.

Gate de saída:

- checkout limpo em VM nova instala, cria, formata, testa e executa uma calculadora;
- dois usuários ou agentes externos repetem o tutorial sem conhecimento interno;
- exemplos executam em Windows e Linux no interpretador de referência;
- regressão hosted permanece `ready`.

### R3 — Interface AI-first Graph/Patch

Dependência: núcleo de R1; pode avançar em paralelo com o fim de R2.

Estimativa: 8 a 16 semanas.

Entregas:

- schema canônico Graph/Patch com IDs estáveis;
- projeção lossless AILIG-G <-> Graph/Patch <-> CIR;
- patches transacionais, precondições, conflitos, rebase e rollback;
- grammar/constrained decoding gerada dos registries;
- adapter MCP para compiler, diagnostics, tests e package metadata;
- corpus de tarefas de criação, modificação, diagnóstico e reparo;
- benchmark por tokens, validade sintática, validade semântica, precisão do patch,
  tentativas de reparo e custo total.

Gate de saída:

- 100% de roundtrip no corpus normativo;
- patch inválido nunca alcança execução;
- resultado é independente do fornecedor do modelo;
- reparo converge dentro do budget ou falha com diagnóstico determinístico;
- Graph/Patch demonstra redução mensurável de tokens sem perda de informação.

### R4 — Backend portátil WebAssembly Component

Dependência: R1; integração pública após R2.

Estimativa: 12 a 24 semanas.

Entregas:

- lowering `pure` de CIR para WebAssembly;
- empacotamento como Component com WIT gerado;
- adapter de capacidades hosted para WASI;
- suporte explícito a traps, Result, cancelamento e budgets;
- source maps, traces e provenance até o componente final;
- runner de referência Windows/Linux.

Gate de saída:

- equivalência com o interpretador em todo o corpus suportado;
- fuzzing diferencial CIR versus Wasm;
- ausência de imports ambientais não declarados;
- pacote reproduzível e verificável offline;
- falha de feature externa produz fallback ou diagnóstico, nunca mudança semântica.

### R5 — Backend Linux nativo e cadeia de confiança

Dependência: R1, R2 e subconjunto estabilizado de R4.

Estimativa: 16 a 32 semanas.

Entregas:

- lowering declarativo para Cranelift;
- ABI Linux documentada para o perfil suportado;
- validação de tradução vinculada ao hash exato do backend;
- fuzzing interpretador/Wasm/nativo em matriz;
- builds reproduzíveis, in-toto, SLSA, SBOM e Sigstore Bundle;
- política de vulnerabilidade e atualização de backend.

Gate de saída:

- programas suportados produzem resultados e traces equivalentes nos três engines;
- provenance identifica source, registries, target, backend e regras de lowering;
- um rebuild independente corrobora os artefatos publicados;
- ausência de validação impede publicação, em vez de gerar apenas aviso.

### R6 — AILIG Developer Preview

Dependência: R1 a R5 nos subconjuntos declarados.

Objetivo: primeira distribuição pública honesta para desenvolvedores e IAs.

Gate de saída:

- todos os P0 de `AILIG_DEVELOPER_PREVIEW_GATES.md` concluídos;
- linguagem, profiles, packages e compatibilidade possuem política de versão;
- portable backend e Linux native backend suportados;
- documentação, exemplos e conformance são instaláveis fora do monorepo;
- release assinada, com checksums e provenance verificáveis;
- limitações conhecidas publicadas e testadas fail-closed;
- duas releases consecutivas respeitam o contrato de compatibilidade anunciado.

### R7 — Systems e freestanding

Dependência: Developer Preview estável; protótipos anteriores não são release gates.

Estimativa: programa de 6 a 18 meses.

Entregas:

- modelo final de layout, referências, regiões, inicialização e alocação;
- atomics e memória concorrente;
- volatile, MMIO, FFI/ABI, linker sections e target descriptions;
- fronteira unsafe pequena, rastreável e negativa por padrão;
- integração com descrições formais de ISA quando disponíveis;
- ELF freestanding mínimo gerado por AILIG.

Gate de saída:

- binário AILIG inicializa em QEMU e emite serial verificado;
- testes negativos cobrem aliasing, use-after-free, layout e escape de unsafe;
- target e toolchain são reproduzíveis;
- nenhuma dependência hospedada aparece no binário freestanding.

### R8 — Auto-hospedagem progressiva

Dependência: R6 para frontend; R7 para runtime de baixo nível.

Entregas:

- parser/formatter AILIG escritos no subconjunto congelado;
- validator e package tooling migrados por componentes;
- compilador AILIG compila uma revisão fixada de si mesmo;
- bootstrap triplo produz artefatos semanticamente equivalentes;
- Python/Rust deixam de ser requisitos de uso normal, permanecendo oráculos durante
  a janela de transição.

Gate de saída:

- build de estágio posterior converge;
- conformance completa é igual ou melhor que a bootstrap;
- rollback para toolchain anterior é testado;
- duas releases não dependem de comportamento não especificado do bootstrap.

### R9 — Kernel base CDBOS em AILIG

Dependência: R7 e componentes essenciais de R8.

Entregas iniciais:

- boot, memória física/virtual, interrupções, scheduler e IPC;
- drivers inicialmente em espaço de usuário, com capacidades;
- journal, update transacional e rollback desde o boot;
- console operacional focado em IA, sem desktop obrigatório;
- QEMU como gate antes de bare-metal.

O kernel não precisa emular Windows e Linux internamente. Ele fornece primitives
seguras para personalidades, VMs, containers e tradutores supervisionados.

### R10 — IA local, personalidades legado e armazenamento AI-native

Dependência: kernel e toolchain estáveis.

Programa contínuo:

- runtime local de inferência e memória operacional;
- Codex/IA remota como consultoria substituível;
- execução Linux nativa/containerizada;
- Windows por Wine/VM/personality conforme compatibilidade;
- catálogo semântico de aplicações e intenções;
- sistema de armazenamento CDBOS orientado a objetos, conteúdo, provenance,
  snapshots e transações;
- pesquisa de ISA ou aceleradores próprios somente com benchmark que justifique.

## 8. Caminho crítico imediato

Até R1 e R2 terminarem, o trabalho principal deve seguir esta ordem:

1. **concluído em 2026-08-26:** publicar uma matriz única de versões CIR,
   schemas, registries e perfis;
2. **classificação concluída; consolidação ativa:** eliminar contradições e
   duplicações apontadas pela matriz;
3. fechar a álgebra de tipos e a semântica de erros/efeitos;
4. expandir o corpus manual de 19 para pelo menos 100 programas distintos;
5. transformar os quatro exemplos atuais em uma suíte inicial de 25 usos reais;
6. tornar o gate de promoção uma consequência automática das evidências;
7. congelar o subconjunto pure;
8. concluir a instalação e conformance externa;
9. iniciar Graph/Patch e Wasm apenas sobre o subconjunto congelado.

O hosted vertical slice permanece como regressão obrigatória, mas não recebe novas
features que não desbloqueiem diretamente R1-R4.

## 9. Regras de execução do roadmap

### 9.1 Limite de trabalho em progresso

- um marco principal ativo;
- no máximo duas linhas auxiliares, desde que desbloqueiem o marco principal;
- experimento futuro vive fora do caminho de release e não altera registries estáveis;
- kernel, filesystem próprio e IA local não competem com o Developer Preview.

### 9.2 Nenhum progresso apenas por documentação

Um novo conceito normativo precisa entregar, no mesmo incremento ou em incremento
explicitamente bloqueado:

- definição versionada;
- exemplos positivo e negativo;
- vetor de conformance;
- validação Python/Rust durante o bootstrap;
- diagnóstico estável;
- nota de compatibilidade/migração;
- uso em pelo menos um programa ou backend.

### 9.3 Controle de proliferação

Antes de criar um schema ou spec:

- verificar se o conceito pertence a um registry existente;
- preferir geração a duplicação;
- declarar owner, status, versão e regra de aposentadoria;
- impedir duas autoridades normativas para o mesmo conceito;
- exigir motivo ligado ao gate corrente.

### 9.4 Definição de concluído

`implemented` significa código presente.

`validated` significa código, testes e evidência reproduzível.

`supported` significa documentação pública, compatibilidade e release policy.

`stable` significa contrato normativo, conformance externa e duas releases sem quebra
incompatível não anunciada.

## 10. Métricas que passam a governar o projeto

Métricas de maturidade:

- porcentagem das regras normativas com vetores positivos e negativos;
- programas semanticamente distintos, não apenas casos generated;
- número de projetos externos que usam apenas a CLI pública;
- paridade entre interpretador, Wasm e nativo;
- taxa de builds reproduzíveis;
- compatibilidade de artefatos entre versões;
- tempo até diagnóstico e correção de um programa inválido;
- taxa de patches AI válidos na primeira tentativa e após reparo limitado;
- tamanho/tokenização de AILIG-G versus Graph/Patch;
- vulnerabilidades e divergências encontradas antes da release.

Não são métricas de maturidade por si só:

- quantidade de arquivos;
- quantidade de schemas;
- linhas de código;
- número de documentos;
- número de commits.

## 11. Política de versões e releases

- versões `0.x` podem evoluir, mas toda quebra é declarada e migrável;
- formato CIR, language profile, package manifest e backend ABI têm versões separadas;
- um artefato registra todas as versões e hashes necessários para reprodução;
- mudanças incompatíveis exigem migrator, corpus old/new e nota de release;
- recursos experimentais são namespaced e não entram silenciosamente no core;
- AILIG 1.0 exige os quatro perfis normativos, conformance externa, backends portátil
  e nativo, compatibilidade demonstrada e toolchain suficientemente auto-hospedada;
- CDBOS 1.0 é uma meta separada e posterior; não bloqueia a utilidade do AILIG como
  linguagem independente.

## 12. Principais riscos e controles

| Risco | Controle |
|---|---|
| tentar ser universal cedo demais | subconjuntos por perfil e gates incrementais |
| especificar muito e usar pouco | exemplos, projetos externos e backends como critérios de saída |
| Python e Rust repetirem o mesmo erro | implementação limpa pela spec, fuzzing, validator independente e tradução validada |
| divergência entre CIR e backend | equivalência diferencial e evidência vinculada a hashes |
| IA produzir estrutura válida porém ação errada | contratos, simulação, autorização e verificação pós-condição |
| dependência excessiva de padrão externo instável | adapters versionados e semântica própria |
| supply-chain comprometer compilador | SLSA, in-toto, Sigstore, rebuild e dependências fixadas |
| kernel atrasar a linguagem | Developer Preview independente do CDBOS kernel |
| auto-hospedagem esconder bugs bootstrap | estágios múltiplos, oráculos preservados e rollback |
| formatos antigos ficarem ilegíveis | upgrade chain e corpus de compatibilidade permanente |

## 13. Itens deliberadamente adiados

Até a conclusão do Developer Preview, não são foco principal:

- sistema de arquivos físico próprio;
- novo esquema de particionamento;
- ISA própria;
- driver framework completo;
- compatibilidade geral com programas Windows;
- treinamento da IA local definitiva;
- substituição imediata de Python e Rust;
- otimização agressiva antes da validação de equivalência.

Esses itens permanecem na visão CDBOS, mas voltarão ao caminho crítico apenas quando
as dependências técnicas descritas em R7-R10 existirem.

## 14. Fontes primárias da revisão 2026-08-08

IR, versionamento e validação:

- MLIR Bytecode Format: https://mlir.llvm.org/docs/BytecodeFormat/
- MLIR IRDL: https://mlir.llvm.org/docs/Dialects/IRDL/
- Alive2: https://github.com/AliveToolkit/alive2
- Bytecode Alliance, segurança e correção no Wasmtime:
  https://bytecodealliance.org/articles/security-and-correctness-in-wasmtime
- Bytecode Alliance, advisories de 2026 e vínculo entre modelo e código:
  https://bytecodealliance.org/articles/wasmtime-security-advisories

Backends e interfaces:

- WebAssembly Component Model, async: https://component-model.bytecodealliance.org/design/async.html
- Cranelift/ISLE: https://bytecodealliance.org/articles/cranelift-progress-2022
- Sail ISA language: https://github.com/rems-project/sail
- MCP tools, revisão atual: https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/docs/specification/2026-07-28/server/tools.mdx

Capacidades, formatos e IA estruturada:

- CHERI-RISC-V: https://riscv.github.io/riscv-cheri/
- RFC 8949, deterministic CBOR: https://www.rfc-editor.org/rfc/rfc8949.html
- XGrammar: https://github.com/mlc-ai/xgrammar

Cadeia de suprimentos:

- SLSA 1.2: https://slsa.dev/spec/v1.2/
- in-toto specifications: https://in-toto.io/docs/specs/
- Sigstore Bundle Format: https://docs.sigstore.dev/about/bundle/

## 15. Próxima decisão de engenharia

A matriz normativa R1 0.1 e sua primeira consolidação foram concluídas em
2026-08-26:

- 161 documentos e registries classificados;
- 199 JSON Schemas com identidade única e draft verificado;
- versões 0.1 a 0.4 inventariadas sem tratá-las como uma única versão da linguagem;
- 12 lacunas semânticas ainda ligadas aos gates que bloqueiam;
- `LANGUAGE_TYPE_REGISTRY_0_3.json` supersede 0.2 e reconcilia `bytes<N>` e
  `string<N>` com schema e validadores independentes Python/Rust;
- o erro de arredondamento de `u64::MAX` introduzido durante a geração foi detectado
  pelos validadores e corrigido antes da publicação.

O próximo incremento deve transformar o `freeze_candidate` do registro 0.3 em
conformance executável, não apenas em uma lista revisada:

1. publicar um manifesto versionado de conformance para o subconjunto `pure`;
2. ligar cada tipo marcado `executable` a vetores Python/Rust, AILIG-G, CIR e execução;
3. provar com vetores negativos que tipos `not_frozen` não entram silenciosamente no
   contrato congelado;
4. gerar o estado do gate a partir dessas evidências, sem edição manual;
5. manter o candidato como `partial` até todas as linhas do manifesto passarem;
6. após o freeze do subconjunto, implementar construção, matching e propagação de
   `Result`, próximo bloqueador P0 da linguagem utilizável.

Essa ordem evita expansão horizontal sobre semântica móvel e transforma o registro de
tipos e a matriz em gates executáveis, não em documentação passiva.
