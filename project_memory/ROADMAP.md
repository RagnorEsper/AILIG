# AILIG · Roadmap de desenvolvimento pós-M9

## Consolidação — 2026-12-30

A branch `develop` foi criada a partir de `ba26be071358133ef29c9ca56d8def06a612033e`, 128 commits à frente da referência main `fc089151ea6a8f53d6a474bc60fd98aa9efd501d`, sem divergência. Os PRs #45–67 formam uma cadeia; preservar branches e PRs até verificar ancestralidade individual e CI integrada. Main permanece estável.

M10 permanece aberto. A evidência [native-module-provenance](../bootstrap/native-module-provenance.txt) registra planos 258–260 e três imports C: `layout_freestanding_source`, `layout_process_cir`, `layout_validate_tokens`. Próximo marco: consolidar grants locais em arenas com offsets verificados, preservando permissões, limites e ABI V5 (oito regiões); integrar resolução de terminadores e migrar subsistemas completos. Não aumentar o limite sem decisão arquitetural e testes. Bootstrap integral em duas cadeias limpas ainda pendente; não confundir com reconstruções parciais. M10.1, M11, lacunas normativas e reprodução externa mantêm os critérios existentes. Não iniciar novos benchmarks amplos antes da autonomia.


**27/12/2026 · Prioridade atual de desenvolvimento**

Seguir o [plano M10-A a M10-E](../AILIG_RESEARCH_AND_ROADMAP.md#m10--compilador-em-ailig-e-bootstrap-reproduzível--em-desenvolvimento).
A prioridade é a autonomia por subsistema. Registrar a cada etapa o que ainda
depende do host e quais artefatos foram comparados.

1. M10-A, concluído no Linux x86-64. Runtime, propriedade de memória e chamadas Linux.
2. M10-B, em andamento. Biblioteca de texto, buffers, ordenação, JSON e integridade.
3. M10-C. Parser, tipos, diagnósticos e geração de CIR.
4. M10-D. Validação de CIR e emissão AMD64.
5. M10-E. Autocompilação completa em Linux limpo, sem dependência operacional
   de C, Python ou Rust. Duas reconstruções, estágios 2 e 3 idênticos, auditoria
   de símbolos e reprodução independente antes do aceite.

6. M10.1, planejado após o aceite técnico do M10. Congelar a referência autônoma e
   otimizar com perfil, assembly GCC/LLVM, registradores, inlining, propagação de
   constantes, eliminação de redundâncias, seleção de instruções, laços e SIMD.
   Durante M10, limitar otimizações a simplificações diretamente relacionadas à
   migração e correção de gargalos impeditivos. O M11 mantém sua dependência
   do M10 e seu escopo de ferramentas próprias.

**Demais frentes do projeto**

1. Completar funcionalidades e tratar as lacunas normativas de sistemas e edição de grafos.
2. Registrar gargalos conhecidos do compilador, da execução e da memória. Otimização profunda no M10.1.
3. Preservar a semente Linux M9 e reservar o montador e o linker próprios para M11.
4. Finalizar a distribuição multiplataforma e validar o candidato.

O [reconhecedor incremental](../bootstrap/README.md) em AILIG aceita identificadores e inteiros decimais. A função `scan` separa lexemas em assinaturas e corpos de funções e informa erros por deslocamento em bytes. O analisador reconhece o cabeçalho canônico de versão e literais com escapes JSON. O [validador de literais](../bootstrap/value.ailig) verifica UTF-8, escapes, escalares char e Base64URL canônico com limites de capacidade. O [parser de declarações](../bootstrap/declaration.ailig) associa literais de let a char, bytes e string, incluindo a capacidade. O parser de let valida bool e os dez tipos inteiros de 8 a 128 bits. O [parser de assinaturas](../bootstrap/README.md) reconhece fn e export fn, parâmetros únicos em ordem e tipos de retorno simples. A [validação do bloco de entrada](../bootstrap/README.md) confere quantidade, ordem e tipos dos parâmetros e retornos diretos de parâmetros. O [bloco de entrada](../bootstrap/README.md) aceita declarações locais com literais e retorno de parâmetros ou valores locais. O [parser do bloco de entrada](../bootstrap/README.md) valida operações aritméticas inteiras entre parâmetros e valores locais. O parser aceita comparações de inteiros e operações booleanas encadeadas. O parser valida operações bit a bit e deslocamentos com distância u32. O parser valida conversões explícitas entre inteiros nos três modos do compilador. O parser valida chamadas diretas a funções declaradas, incluindo ordem, quantidade e tipos dos argumentos e tipo de retorno. O [módulo de fluxo](../bootstrap/flow.ailig) valida jump e branch isolados, incluindo destinos, argumentos e condições. O [teste integrado](../tools/bootstrap/test_graph.py) valida funções com múltiplos blocos. O [módulo de grafo](../bootstrap/graph.ailig) detecta ciclos e blocos inacessíveis com a pilha mantida em Python. O [validador experimental de módulos](../tools/bootstrap/test_module.py) verifica assinaturas, exportações, ordem dos nomes e ciclos de chamadas diretas no perfil pure. A [reconstrução parcial](../bootstrap/hosted-linux.json) reproduziu seis componentes em duas séries de três passagens. O teste estático isolado repetiu 12.009 transições. O M10 continua aberto. O [leitor estático](../tools/bootstrap/storage.c) usa C e AILIG para ler e indexar até 1 MiB por fonte nas passagens 2 e 3. Os seis arquivos passaram em isolamento sem Python ou Rust. O [controlador nativo de escopos](../tools/bootstrap/scopes.c) indexa símbolos, funções e destinos e mantém a pilha de travessia com transições em AILIG. A extensão local da PR #66 armazena assinaturas e monta as adjacências em C. Falta reproduzir a suíte isolada em Linux. O índice em C delimita funções e blocos para a validação e a geração de CIR. O índice já consome AILTOK01 diretamente. O controlador nativo gera os eventos dos blocos. O controlador C e flow.ailig validam jump e branch diretamente. O controlador C valida e registra assinaturas de funções e blocos com declaration.ailig. O controlador C e os reconhecedores AILIG validam os corpos das funções no percurso de módulos. O leitor estático com --validate verifica o módulo pure em C e AILIG, incluindo ordem, exportações e ciclos. A opção --cir emite a CIR canônica do subconjunto bool/u32/u64 em C. O validador --check-cir verifica a CIR canônica escalar sem consultar a fonte. O emissor x86-64 em C gera assembly com --asm ou --asm-cir para os seis componentes. A [reconstrução nativa](../bootstrap/README.md#reconstrução-sem-python-e-rust) reproduziu os estágios 2 e 3 em duas séries sem Python ou Rust. O módulo bootstrap.module em AILIG controla as duas passagens e solicita a travessia das chamadas. O mesmo cursor coordena os blocos de cada função e exige entry. A ação 3 de bootstrap.graph controla a travessia. O evento 32 de declaration.body coordena as linhas de cada bloco. O evento 33 de declaration.body controla o despacho dos tokens do corpo. AILIG também coordena os componentes das operações, a resolução dos desvios e as opções do leitor. Os leitores reconstruídos aceitam os recortes M4 de pilha u64 e M9 de registros planos, com CIR e assembly idênticos à referência. O estágio inicial atual usa o assembly produzido com o M9 verificado. Ver bootstrap/native-probes.txt. O controlador consulta module.main para dimensionar buffers e conferir intervalos dos tokens. A ação 55 controla linhas físicas e comentários de pure 0.3. A ação 63 decide o avanço do cursor, a emissão e a classificação de erros léxicos. A ação 71 formata os diagnósticos do leitor, incluindo linha, posição e estado léxico. A ação 79 seleciona canal e status dos diagnósticos e a 87 calcula posições de pilha e argumentos. O evento 37 valida operações escalares e seleciona instruções. Os seis componentes compilam com o M9 verificado. O host Linux x86-64 fornece main, E/S e reserva de fonte, CIR de entrada e tokens. O emissor experimental Flow 0.5 gera assembly com callbacks read e clock e replay de recibos verificados. A geração de Flow usa Python. O leitor Linux usa as ações 95 e 103 de AILIG e coordenação em assembly. O executável de tokens dispensa C e libc. O leitor completo ainda depende de layout_validate_tokens, layout_freestanding_source e layout_process_cir. A classificação dos valores JSON do CIR e os limites de profundidade, strings e números passaram para AILIG (ações 111, 119 e 127). As ações 135 e 143 decidem a pontuação de objetos e listas e validam identificadores. A ação 151 compara bytes de chaves e a 159 calcula o índice do quadro na descida e no retorno. O parser é iterativo. As ações 167, 175 e 183 controlam estado, contagem, intervalos e crescimento da árvore. As ações 191, 199 e 207 comparam nomes e calculam o avanço entre campos. C mantém os ponteiros, as listas do esquema e o despacho. Os eventos 38 e 39 de declaration.body classificam primitivos e resolvem tipos de portas. Os eventos 40–54 cobrem regras de tipos e assinaturas, referências, literais, terminadores, emissão escalar, memória e registros. O armazenamento e a serialização ainda usam C. O [emissor de desenvolvimento](../bootstrap/README.md#vetores-no-backend-de-desenvolvimento) compila os três exemplos de buffers. Os [cinco leitores nativos](../bootstrap/README.md#vetores-no-leitor-nativo) aceitam os três exemplos. Os leitores usam a [tabela de tipos em AILIG](../bootstrap/README.md#tabela-de-tipos-em-ailig) e os eventos 58 e 59. Os eventos 60 a 62 delimitam as origens, comparam nomes e calculam o deslocamento da escrita. O evento 63 resolve três parâmetros. slot_write recebe vetor, índice e valor e faz a indexação em AILIG. Os eventos 64 e 65 controlam a busca e a seleção das instruções de vetor. C ainda formata o texto. O leitor transfere ponteiro e comprimento em layout_output. As ações 215, 223 e 231 planejam o crescimento, as inserções e o fechamento do CIR. As ações 239 e 247 selecionam perfil, nome, esquema do corpo e inclusão dos tipos. M10-A concluído no Linux x86-64. M10-B em andamento. A ação 255 dimensiona as saídas Linux e o controlador usa mmap e munmap. A ação 263 dimensiona as regiões temporárias do JSON, texto, nós e parâmetros CIR. A validação por intervalos dispensa a cópia integral para o hash. A ação 271 controla o crescimento das tabelas. Escopos, registros, tokens e grafos usam memória nativa no Linux. As ações 279, 287 e 295 controlam o hash e as colisões. O runtime Linux percorre os baldes e fornece 11 primitivas de memória e texto. O leitor Linux completo usa _start e -nostdlib. As ações 303, 311 e 319 calculam filhos do heap, dígitos e classes de bytes. As ações 327, 335, 343 e 351 controlam as fases do heap, os grupos numéricos e os limites dos campos. O resumo SHA-256 usa a ação 335 para a saída hexadecimal. As ações 359 a 391 selecionam filhos, interpretam formatos e fornecem prefixos dos cinco campos de resumo. As ações 399 a 439 calculam expansão, rodadas e soma SHA-256. A ação 447 fornece 15 fragmentos de esquema. As ações 455 e 463 fornecem constantes, estado inicial e preenchimento SHA-256. As três novas entradas públicas de bootstrap.module reduzem o custo das chamadas. As ações 471 a 503 fornecem 39 formatos escalares e planejam aridades, referências, portas e bytes seguros. A ação 511 fornece 91 formatos de fonte, CIR e assembly dos recortes M4/M9. A ação 519 planeja os tipos de resultado e das portas, os efeitos e a alocação das operações de memória. cell_read/cell_write transferem acessos aos valores de escopo e aos resultados da API de registros para AILIG. O SHA nativo usa slot_read/slot_write para as constantes, expansão e estado persistente; shapermute permuta os pares. A ação 535 empacota os intervalos das assinaturas; os tipos dos parâmetros e os campos de assinatura usam células AILIG. graph.main 11–15 controla cores de dois bits e quadros u64. A ação 527 planeja comprimento lógico e cópia de write_part. Células u8/u32 cobrem adjacência CSR, baldes de escopo, comprimento de nomes e bytes SHA-256. Retome pelo endereçamento, percurso e coordenação de nós. A otimização profunda fica no M10.1 após o M10. Compare leitores com tools/bootstrap/compare_readers.py. A aritmética da compressão SHA-256 usa AILIG. C mantém o percurso dos blocos e os pares locais de trabalho. A auditoria bootstrap/native-output-host.txt registra três importações restantes. A montagem das operações e terminadores permanece no escopo M10-C. O leitor temporário ainda depende de C. Use audit_buffers.py com --readers-only e preserve o ZIP M9. M10 aberto. Ver bootstrap/native-host.txt e bootstrap/flow-linux.txt.

As novas comparações entre linguagens, campanhas de modelos e reprodução externa ficam para a fase final. Os protocolos abaixo permanecem como referência. Durante o desenvolvimento, manter testes funcionais, conformidade, estabilidade e regressões.

Este plano detalha a execução do [roadmap M0–M11](../AILIG_RESEARCH_AND_ROADMAP.md) a partir do [PR #13](https://github.com/RagnorEsper/AILIG/pull/13). Mantém os critérios de aceite, a [matriz normativa](../ailig/spec/NORMATIVE_MATRIX_0_1.md) e os [requisitos de publicação](../ailig/spec/AILIG_DEVELOPER_PREVIEW_GATES.md). A numeração abaixo organiza o trabalho depois do M9. M10 e M11 continuam reservados à autonomia.

## O que muda com os resultados

| Plano anterior ou sugestão | Evidência | Decisão |
|---|---|---|
| Revisar M0–M9 e congelar uma referência | [Revisão aprovada](../docs/AILIG_M0_M9_REVIEW.md) em `315ee5f`. O [M9](../docs/AILIG_M9_ACCEPTANCE.json) cobre os pacotes `a50f52f` | Usar a primeira revisão para comparar desempenho. Preservar a segunda para rastrear distribuição |
| Terminar toda a comparação antes de otimizar | O [piloto Linux](../docs/benchmarks/README.md) confirmou 288 resultados. No banco com 128 palavras, a mediana da AILIG foi 251,563 ms e o pico de RSS chegou a 69.904 KiB | Iniciar o diagnóstico agora. A medição inclui inicialização, validação e recibos. Ainda não identifica a causa |
| Criar uma representação compacta para IA | Nos [12 reparos pareados](../docs/novel/tokens.json), a fonte somou 2.268 tokens locais, a projeção 8.032 e o CIR ligado 15.293 | Usar a fonte como controle. Experimentar compactação quando o contexto crescer. Manter o CIR como referência de validação |
| Executar 100 mudanças e avaliar modelos | Os 100 controles restauraram mutações independentes com inverso conhecido. O [ensaio](../docs/novel/README.md) teve 28 acertos iniciais em 30, incluindo três abstenções. Quatro dos seis programas compilaram e passaram de primeira | Separar controles automáticos, geração por modelos e manutenção acumulada. Avaliar os custos de correção |
| Avançar para 1.0 e autonomia | O aceite técnico do M9 é experimental. A publicação e duas lacunas semânticas continuam abertas | Tratar distribuição, estabilidade e autocompilação como decisões distintas |

## 1. Medir onde estão os custos

As duas frentes abaixo podem começar juntas. A primeira prioridade de implementação é o perfil de execução do banco em memória.

### 1A · Execução e memória

A [etapa 1A](../docs/benchmarks/PHASES.md) mediu quatro tarefas em processos novos no Linux. A remoção experimental de uma cópia do resultado preservou as saídas do piloto. O ensaio com seis chamadas por processo preservou as 72 saídas e reduziu o tempo mediano por chamada nas 12 combinações. O [ensaio nativo](../docs/benchmarks/PHASES.md) reproduziu os 72 valores com núcleos escalares e laço C. O banco exigiu uma conversão experimental. O [ensaio com arrays](../docs/benchmarks/PHASES.md) validou 192 lotes nativos, 48 chamadas inválidas e 128 entradas adicionais de conversão. O [diagnóstico 1A](../docs/benchmarks/PHASES.md) foi concluído para o piloto Linux. Os 288 pares de tempo não mostraram vantagem repetível dos arrays. Manter a ABI experimental isolada durante a etapa 1B.

- Preservar o [piloto original](../tools/bench/pilot.py) e criar um modo de comparação entre revisões em cópias isoladas. Registrar SHA, árvore, binário, opções, sistema e hardware de cada execução.
- Medir inicialização, leitura e decodificação, validação, execução, construção de rastros e recibos, serialização e saída. Medir o processo completo também sem instrumentação para estimar a interferência do medidor.
- Começar pelo banco e repetir no interpretador, compressor e máquina virtual. Manter os tamanhos de 1, 16 e 128 palavras. Separar processo novo, execuções repetidas no mesmo processo e código nativo quando suportado.
- Registrar tempo de parede, CPU, pico de memória, tamanho dos artefatos e falhas. Comparar referência e candidato na mesma máquina, alternando a ordem. Publicar amostras, mediana e dispersão. Reservar percentis de cauda para séries maiores.

**Saída.** Reproduzir os 288 resultados, explicar as etapas dominantes e medir a variação entre rodadas. Se o efeito observado ficar dentro dessa variação, repetir antes de escolher uma otimização.

### 1B · Projetos reais e manutenção

O [controle da etapa 1B](../docs/chain/README.md) passou em 100 versões acumuladas, 600 casos nos executores Python e Rust e 100 reversões. Das 100 edições, 72 apenas ampliam um limite.

A [máquina de duas instruções](../docs/modules/README.md) cobre 918 linhas, 11 módulos, migração de interface e reversão. A correção de importações está integrada aos vinculadores Python e Rust nesta revisão. O [classificador Unicode](../docs/modules/README.md) atingiu 9.554 linhas em 13 módulos com 26 casos pareados. O [projeto Unicode de 50.875 linhas](../docs/modules/README.md) cobre 22 módulos, 17 dependências transitivas e oito cenários de resolução. As três escalas de desenvolvimento foram atingidas.

O [banco em memória](../docs/bank/README.md) passou por cinco versões com consulta por chave, atualização condicional, quota e cancelamento. Foram 265 casos, quatro controles negativos de vinculação e quatro restaurações. A [compressão incremental](../docs/stream/README.md) cobre codificação e decodificação de símbolos de quatro bits, 66 testes de ida e volta e 22 fluxos inválidos. O adaptador Python mantém o estado entre chamadas. O [interpretador de atribuições](../docs/interpreter/README.md) executou 174 instruções em 13 programas. Os 49 erros preservaram as variáveis. A [máquina virtual](../docs/stackvm/README.md) executou 339 programas com saltos e pilha, limitada a oito bytes de código e 32 passos. As quatro famílias têm controles de desenvolvimento.

A [avaliação de manutenção](../docs/maintenance/README.md) validou quatro etapas cumulativas sobre 131 entradas, com duas correções na segunda etapa, quatro incompatibilidades rejeitadas e três reversões. A autoria foi compartilhada entre tarefas e respostas. Manter a avaliação independente pendente e usar novos casos reservados.

- Preservar as 100 mutações independentes como regressão. A [segunda sequência cumulativa](../docs/fused/README.md) passou em 100 alterações de lógica, 100 reversões recompiladas e 1.592 casos por implementação. As [migrações de interface](../docs/fused/README.md) cobrem 11 alterações, 20 combinações incompatíveis e 11 reversões, com 926 casos por implementação. O [controle de esclarecimentos](../docs/clarify/README.md) validou 308 decisões determinísticas e 328 casos por executor. O [piloto Codex](../docs/clarify_live/README.md) registrou 30/30 decisões corretas e 429.580 tokens, com 120 eventos de erro intermediários. A próxima comparação exige novos itens pareados entre linguagens e identificação do modelo.
- Criar três escalas propostas de aproximadamente 1 mil, 10 mil e 50 mil linhas, em módulos com dependências reais. Registrar também operações, nós e módulos afetados. Evitar preenchimento por repetição artificial. Quando o perfil impedir uma escala, publicar o limite encontrado.
- Evoluir as quatro famílias para um interpretador com variáveis e erros, compressão e descompressão de fluxos, banco com índices e transações e máquina virtual com saltos e pilha. Definir entradas, saídas, erros e oráculos comuns a AILIG, Python, Rust e C.
- Cobrir mudanças locais, alterações de interface entre módulos, refatorações e diagnóstico de falhas. Incluir casos em que o modelo precisa descobrir o local da alteração e casos sem informação suficiente.

**Saída.** Reproduzir a sequência a partir de uma cópia limpa. Publicar o conjunto de desenvolvimento e manter um conjunto de avaliação separado, com hashes fixados antes das respostas. Registrar funcionalidades ausentes sem substituir silenciosamente a implementação em AILIG por código auxiliar.

## 2. Reduzir custos sem perder correção

### 2A · Executor e backend, após M10 e diagnóstico 1A

| Se a medição apontar para… | Primeiro experimento | Controle obrigatório |
|---|---|---|
| Carga e validação | Reutilizar o artefato validado em memória, vinculado a conteúdo, versão, perfil e limites | Rejeitar alterações, revisão obsoleta e mudança de permissões |
| Cópias, rastros e recibos | Reduzir alocações e serializações repetidas | Confirmar identidades, diagnósticos e reprodução dos recibos |
| Interpretação | Comparar execução especializada e emissão nativa no subconjunto suportado | Conferir semântica de overflow, erros, orçamento e paridade entre executores |
| Inicialização | Comparar processo novo com sessão persistente isolada | Testar vazamento de estado, revogação de capacidades e recuperação |

Trabalhar em uma hipótese por vez. Aprovar uma mudança quando o ganho se repetir acima do ruído medido, com custos de memória e latência documentados e sem regressões funcionais. Se a melhoria depender de desativar verificações obrigatórias, descartá-la.

### 2B · Contexto para IA, após a primeira escala de 1B

A [seleção por função](../docs/context2b/README.md) economizou 19,93% na entrada local dos 100 reparos. Na etapa 2C com nomes neutros, acertou 12/12 contra 9/12 do recorte por bloco. A [localização entre módulos](../docs/context2b/README.md) acertou 6/6 defeitos isolados com fonte completa. O [ensaio de falhas combinadas](../docs/context2b/README.md) corrigiu 6/6 pares nas duas modalidades e reduziu o total registrado em 4,87% com seleção por testes de contrato. A [recuperação por testes de limite](../docs/context2b/README.md) identificou seis defeitos fora da cobertura inicial com economia de 6,20% no total registrado. O [diagnóstico combinado](../docs/context2b/README.md) evitou quatro novas tentativas em quatro cenários de cobertura parcial e economizou 3,69% frente à fonte completa. A [avaliação de cobertura](../docs/context2b/README.md) registrou 8,52% mais tokens com seleção após uma tentativa adicional. O mínimo opcional de dependências foi testado localmente. A [amostra reservada 2C](../docs/context2b/README.md) validou a proteção em 19 chamadas reais, com 6/6 acertos iniciais e 3,35% menos tokens que a fonte completa na modalidade protegida. Manter o mínimo opcional. O [ensaio de símbolos da RFC 4648](../docs/context2b/README.md) comparou quatro estratégias sem informar o número de defeitos. A indicação de cobertura integral reduziu o total observado em 3,86% frente à fonte completa. A [comparação aleatória](../docs/context2b/README.md) economizou 2,76% em tokens e levou 21,14 s adicionais. A reutilização opcional reduziu em 47,57% a preparação local em ensaio separado. O [ensaio real do cache](../docs/context2b/README.md) preservou 12/12 respostas corretas e reduziu a preparação em 47,57%, com tempo total praticamente igual. Manter o cache opcional. O [ensaio G1 e G6](../docs/diagnostics/README.md) validou as quatro correções na primeira tentativa. A orientação é opcional e preserva o compilador. A reprodução por terceiros permanece pendente.

1. Comparar a mesma tarefa com fonte completa, recorte de fonte com dependências, CIR ligado e projeção seletiva. Testar seleção automática antes de introduzir uma nova sintaxe.
2. Se persistir redundância, prototipar uma representação compacta com referências locais e envio incremental. Medir o custo de dicionários, sincronização, contexto adicional e recuperação de versões obsoletas.
3. Reconstruir no ambiente local as identidades completas, conferir origem, tipos, efeitos e escopo, validar o patch e reexecutar testes. Uma referência curta nunca concede autorização.
4. [Piloto G1/G6 concluído](../docs/diagnostics/README.md). Ampliar a amostra antes de promover a orientação à mensagem padrão.

**Saída.** Adotar o formato compacto apenas nas classes de tarefa em que reduzir o consumo total por solução correta frente ao melhor controle de fonte, sem piorar correção ou segurança. Se o recorte de fonte vencer, adotá-lo como padrão para essa classe.

## 3. Validar com modelos independentes

O [avaliador existente](../tools/bench/trials.py) cobre 300 solicitações públicas, uma tentativa por caso e três representações. Usá-lo para calibrar a coleta. Para demonstrar generalização, ampliar o avaliador para os novos formatos e o conjunto reservado de 1B.

- Fixar versões de modelos e tokenizadores, ferramentas, limites e política de tentativas. Usar sessões isoladas, variar a ordem e repetir as comparações com pelo menos dois modelos, conforme disponibilidade e orçamento autorizado.
- Comparar representações na mesma linguagem e linguagens na mesma tarefa em experimentos separados. Incluir localização, leitura, edição, validação, falhas, pedidos de contexto e novas tentativas.
- Publicar acerto inicial e final, rejeições, abstenções justificadas, regressões, tempo, chamadas e tokens. Separar entrada, saída, cache e raciocínio conforme a definição do provedor. Não somar duas vezes o raciocínio incluído na saída.
- Calcular tokens por solução correta dividindo o consumo de todas as tentativas, inclusive as malsucedidas, pelo número de soluções aprovadas. Informar abstenções à parte. Com telemetria incompleta ou nenhuma solução aprovada, marcar o indicador indisponível.
- Comparar resultados pareados por tamanho e tipo de tarefa, com intervalos de incerteza. Divulgar resultados desfavoráveis e inconclusivos. Manter contagens locais em coluna separada.

**Saída.** Identificar onde a AILIG oferece vantagem, onde custa mais e quais limites persistem. O progresso do executor pode continuar se a telemetria externa estiver indisponível. Uma alegação de economia real depende dessa telemetria.

## 4. Estabilidade e distribuição em paralelo

- **Semântica de sistemas.** Ampliar ABI e memória compartilhada, validar efeitos físicos além da simulação e inicialização além do laboratório M6. Identificar separadamente evidência simulada, emulada e física.
- **Edição por IA.** Demonstrar projeção sem perda no escopo promovido, preservação de origem e de efeitos e paridade comportamental dos reparos. Submeter `systems-effects` e `ai-graph-patch` aos critérios normativos próprios.
- **Distribuição.** Resolver a revisão de redistribuição e a assinatura oficial. Repetir instalação limpa, migração, conformidade externa, integridade e reversão no candidato exato para cada alvo anunciado.
- **Versão 1.0.** Cumprir os critérios aplicáveis de estabilidade, segurança, compatibilidade, documentação e suporte. Manter conformidade, testes negativos, fuzzing e regressão em todas as fases. Uma vantagem em tokens não é requisito de estabilidade.

**Saída.** Publicar a matriz de suporte e os resultados vinculados ao candidato. Enquanto faltarem evidências, manter o escopo experimental e documentar o que impede a promoção.

## 5. Autonomia M10 e M11

**M10.** Após a distribuição validada para Linux x86-64, portar o compilador para AILIG por componentes. Começar pelo parser e diagnósticos, avançar para tipos, CIR e geração de código. Exigir igualdade byte a byte dos estágios 2 e 3 em duas construções limpas e execução sem Python ou Rust instalados.

**M10.1.** Após o M10, executar a otimização profunda com referência autônoma congelada e conformidade preservada.

**M11.** Após M10, implementar montador ou emissão direta, ligação, pacotes offline, depuração e compilação cruzada em pelo menos duas arquiteturas. Reproduzir a cadeia em instalação limpa e listar dependências externas remanescentes.

Os critérios completos de [M10 e M11](../AILIG_RESEARCH_AND_ROADMAP.md) permanecem válidos. A comparação com modelos pode orientar ergonomia e prioridades sem substituir as provas de autonomia.

## 6. Reprodução independente por terceiros

- [ ] **Pendente.** Antes de declarar o projeto concluído, obter um relatório de reprodução de uma pessoa ou equipe externa que não tenha participado do desenvolvimento nem da avaliação original.

O terceiro deve executar os testes funcionais e os experimentos de eficiência da etapa 3 em ambiente próprio, com a revisão candidata identificada. Registrar autoria, data, revisão, ambiente, versões, protocolo, resultados e divergências. Vincular o relatório e as evidências ao candidato e revisar eventuais divergências antes de marcar o requisito como cumprido.

O desenvolvimento e as validações intermediárias podem continuar. Sessões isoladas do Codex e a CI são evidências internas. A conclusão exige reprodução externa documentada, sem exigir que a AILIG apresente economia de tokens.


## 2026-12-26 — M10-B, células estreitas

Base 9ef3814. O recorte M4 aceita referências únicas a u8 e u32 com
carga/escrita e retorno escalar de mesma largura. Quatro auxiliares
gerados transferem acessos a CSR, baldes de escopo, comprimento de
nomes e bytes SHA-256. A ação 511 fornece 91 formatos; a semente
temporária mantém fallback C e os estágios seguintes ligam oito
auxiliares. Os três layout_* ainda dependem de C. M10.1 permanece
reservado à otimização profunda.


## 2026-12-27 — M10-B, endereçamento e quadros CIR

Base be00f2f. O reteste do backend de desenvolvimento da etapa anterior
passou. Ações 543/551 validam o deslocamento de nó e a distância entre
irmãos (nó de 32 bytes, limite 4.194.304); ação 559 conduz o quadro
empacotado, compartilhando a transição da ação 167. Células AILIG
guardam bytes/span/count, índice/controle do quadro e bases do emissor.
Validadores e emissor AMD64, M4 e M9 usam a navegação de nós.
O C ainda materializa ponteiros, aloca, percorre e despacha esquemas.
As três importações layout_* permanecem; M10 permanece aberto.
Próximo passo: metadados das linhas/tokens e coordenação de alocação e
serialização. M10.1 continua reservado à otimização profunda.


## 2026-12-27 — M10-B, tokens e planos de alocação

Base 7187481. Ações 567/575/583 planejam extensões de tabelas e linhas
e reaproveitamento ou criação de blocos de tokens; ações 591/599/607
validam tamanho AILTOK01, eventos, intervalos e ordenação; 615 seleciona
as ligações entre linhas. Eventos, comprimentos, contagens e ligações
usam células u32; campos desalinhados do protocolo usam células u8.
A interface AILTOK01 é preservada. O C ainda materializa endereços,
chama o alocador, copia bytes, percorre e despacha esquemas. Os três
layout_* permanecem. Próximo passo: coordenação de serialização,
operações/terminadores e endereçamento residual. M10 permanece aberto;
M10.1 mantém a otimização profunda.


## 2026-12-27 — M10-B, programas de serialização CIR

Base aa691fe. Ações 623/631 fornecem programas de emissão de operações
e terminadores puros, usando os formatos existentes. 639 valida
índices de braços; 647 controla a navegação de argumentos; 655
normaliza zeros iniciais; 663 classifica tokens escalares e de operação
por palavra, tipo e comprimento. O CIR mantém a ordem canônica.
C aplica os formatos, materializa ponteiros, resolve vínculos e
executa os códigos. As três importações layout_* permanecem.
Próximo passo: parâmetros, blocos e funções, validação/serialização
residual e materialização de ponteiros. M10.1 permanece reservado à
otimização após a autonomia do M10.

## 2026-12-27 — M10-B, serialização de agregados

Base 5350a98. Ações 671/679 dimensionam assinaturas e codificam vínculos
e emissão de parâmetros; 687 valida avanço e limites entre linhas;
695/703 fornecem os programas de blocos e listas; 711/719 classificam
as colisões de nomes e os tokens de cabeçalhos. O CIR canônico e a ABI
permanecem os mesmos. C ainda materializa ponteiros, percorre linhas,
ordena blocos, aloca buffers, resolve vínculos e aplica os programas.
As três importações layout_* permanecem. Continuar a migração pela
emissão AMD64, pelos validadores e esquemas residuais M4/M9.
M10.1 continua reservado à otimização profunda pós-M10.

Execute from_m9.sh, test_json.c e compare_readers.py --cir-mutations.

## 2026-12-27 — M10-B, emissão escalar AMD64

Base fc8aa30. Ações 727/735 fornecem 45 formatos/registradores e
11 exportações da ABI; 743 delimita deslocamentos de pilha; 751
seleciona programas de terminadores; 759/767 planejam argumentos
de saída/entrada; 775/783 coordenam operações e epílogos.
A ABI System V e os bytes de assembly permanecem iguais.
C ainda materializa endereços, resolve escopos, percorre nós, aloca
buffers e interpreta os planos. As três importações layout_* permanecem.
Próximo passo: validação CIR e coordenação de serialização/emissão
freestanding M4/M9. M10.1 mantém a otimização profunda após M10.

Execute from_m9.sh, test_json.c, test_amd64.sh e compare_readers.py.

## 2026-12-27 — M10-B, programas do validador CIR

Base 2f752c3. Ações 791–855 fornecem 32 textos de schemas,
programas de operação/terminador, marcação de assinaturas,
intervalos de identidade, verificação de tipos e nomes de portas,
rota de documento e transição de componentes de opcode.
O C mantém o percurso de nós, materialização, alocação, resolução
de escopos e execução dos programas. As três importações layout_*
permanecem. Próximo passo: coordenação de validação e reconstrução
freestanding M4/M9. M10.1 continua reservado à otimização profunda.

Execute from_m9.sh, test_json.c e compare_readers.py --cir-mutations;
este último inclui 32 rejeições com hashes recalculados.

## 2026-12-27 — M10-B, coordenação freestanding M4/M9

Base d46be76. Ações 863–903: programa de reconstrução canônica,
validação de cabeçalho M4 e aridade, rota de operações de memória,
layout dos campos de registros, máscara u64 de padding e limites
de deslocamentos AMD64. C materializa os dados, resolve vínculos,
percorre, aloca e executa os serviços; as três importações layout_*
permanecem. Próximo passo: reduzir a extração, a resolução e a
materialização residuais; não encerrar M10 antes da autonomia.
M10.1 fica reservado à otimização profunda após M10.

Execute from_m9.sh, test_json.c, test_memory.sh, test_records.sh e
compare_readers.py --cir-mutations, incluindo a fixture record_padding
e as variantes CRLF, LF final ausente e NUL.

## 2026-12-27 — M10-B, composição de memória e aritmética

Base 0ff7f98. A função cell_add é o nono auxiliar recompilado:
ref.load → u64.add.wrapping → ref.store. A ação 911 reconhece o
opcode e a 519 emite o nó. Sete atualizações de contadores reais
usam o novo auxiliar; preservados os limites e a ABI. A função
não é atômica. Comparação independente source/CIR/assembly e
rejeição com identidades recalculadas passaram.

**Bloqueio de composição:** borrowed_cfg e two_borrows têm CIR
válido no frontend hosted, mas não são baixados pelo backend
de desenvolvimento nem pelo leitor nativo. Rodar
python -m tools.bootstrap.audit_composition READER (exit 1 enquanto
o gate estiver aberto). Priorizar CFG de memória com referências,
múltiplos parâmetros de referência e verificação de proveniência;
depois chamadas e loops limitados, antes de retomar a migração dos
percursos de nós, campos, escopos e buffers. Não substituir os
serviços C por assembly com outro nome. Três layout_* permanecem.

Desempenho medido em CPU local, não promoção: ver
bootstrap/native-composition-performance.txt. Avaliação atual
permitida; otimização profunda continua no M10.1.

## 2026-12-27 — M10-B: retorno de referências e proveniência

Até quatro funções e oito blocos acíclicos por corpo, com chamadas
borrow de dois ou três argumentos, assinaturas (ref,u64), (ref,ref)
e (ref,ref,u64). Callees retornam u64 ou ref, main continua retornando
u64. A análise bottom-up propaga origens possíveis dos parâmetros,
com máscaras locais distintas por caminho e máscaras globais de
retorno; ação 927 substitui as origens pelos argumentos reais.
Aliases de um mesmo loan (mesmo com identificadores SSA distintos)
são rejeitados em chamadas/arestas. Não há referências novas,
movimento, alocação ou escape além dos parâmetros emprestados.
Ação 511 formatos 141–146; const.value u64 e chamadas de três
argumentos. cell_mark é o 13º auxiliar compilado; substitui a
comparação/escrita condicional e incremento de descritores em
check_interface, com retorno de ref de mark e leitura em main.
cell_replace e cell_start permanecem disponíveis.
Gate promove borrowed_return, borrowed_select (origem variável
aninhada), borrowed_distinct, borrowed_const, borrowed_scratch e
cell_mark. Retorno de referências resolvido neste recorte.
Gate integral agora falha em borrowed_owned: CIR válido, alocação
stack/revogação em DAG de empréstimos ainda não suportada; alternativa
borrowed_scratch funciona com armazenamento externo fornecido pelo
chamador, não substitui alocação própria. Ciclos proibidos pelo CIR
0.4; desdobramento fixo funciona. Próximo: ownership, revogação e
não escape de memória própria, mais portas, iteração versionada.
Permanecem layout_freestanding_source, layout_process_cir e
layout_validate_tokens; a coordenação física ainda depende de C.
M10 aberto; sem benchmarks; otimização profunda no M10.1.
CI anterior: 11 workflows aprovados, bootstrap cancelado por timeout
no job test_module; os demais 13 jobs bootstrap aprovados. Aumentado
somente o timeout desse job de 15 para 35 minutos, sem remover testes.
Evidência: bootstrap/native-borrowed-returns.txt.

## 2026-12-27 — M10-B: propriedade de memória stack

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

Evidência: bootstrap/native-borrowed-ownership.txt.

## 2026-12-27 — M10-B: leitura de bytes para as três dependências C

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

Evidência histórica: bootstrap/native-byte-arrays.txt.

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
Ver [contratos](../bootstrap/native-runtime-contracts.md) e
[evidências](../bootstrap/native-regions-v1.txt).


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

### Próxima fatia executável (M10-B/C/D)

1. **Executado no caminho estático:** normalização do corpo em layout_events: programação de intervalo,
   terminador, contagem, separadores e cópia por grants; preservar
   contrato do buffer emprestado.
2. **Agenda executada; operações semânticas pendentes:** layout_module/layout_function: plano de agenda de declarações,
   corpos e grafo, com estado de registros e chamadas explícito,
   sem callbacks que deleguem a semântica inteira a C.
3. validate_block e check_cir.inc: migrar vinculação de referências,
   passagem de parâmetros, validação de operações/terminadores e
   proveniência por índices com registros tipados.
4. cir.inc/records.inc/amd64.inc: consumir índices e programas de
   emissão para produzir saída canônica; reduzir coordenação C.
5. Promover lowering geral de regiões, loops e efeitos tipados
   quando os padrões requeridos não couberem no executor atual.
   Gate: ligação sem scopes.c, modos CLI atuais e reconstrução M9.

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

Concluídas a proveniência modular, a projeção de assinaturas e a composição das quatro etapas semânticas por bloco. A próxima etapa exige endereços relativos à arena para resolver as arestas e limitar buscas de nomes a cada campo.

Os três imports C permanecem. Evidências em `bootstrap/native-module-provenance.txt`.
