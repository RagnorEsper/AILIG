# Histórico de fases

Em 02/01/2027, após 2ab92ae, o plano 192 assumiu o ciclo dos recursos de fonte e CIR, a classificação sobre o índice do parser e a comparação canônica. O plano 135 incorporou o descarte e a escrita direta. Os planos 265 e 266 substituíram as comparações indiretas em C na ordenação de tipos e blocos. A [auditoria](AUDITORIA_HOST_2027_01_02.md) passou de 291 para 282 funções alcançáveis e de 134 para 120 compartilhadas, com as três entradas remanescentes.

Em 02/01/2027, após c623b11, 20 callbacks C foram substituídos por regras puras nos quatro módulos AILIG. O plano manual 23 também foi corrigido. O modo de regiões fixas retirou permissões de alocação desnecessárias, inclusive no SHA e nas saídas emprestadas. A [auditoria](AUDITORIA_HOST_2027_01_02.md) registrou queda de 313 para 291 funções, primeiro estágio reproduzido com o M9 fixado e falha de ligação nas três entradas do host.

Em 02/01/2027, a [auditoria de dependências](AUDITORIA_HOST_2027_01_02.md) reproduziu a aceitação indevida de um objeto misturado com C e a sobrevivência de um filho após o prazo do shell. A ligação direta passou a remontar a entrada sem cc e o teste das duas cadeias passou a aplicar o prazo ao grupo. O leitor hospedado permaneceu idêntico. A ligação sem C ainda falha em três símbolos.

Após 264, os três caminhos passaram a manter o descritor do chamador intacto até a decisão final. O plano 243 confere o terminador e a extensão antes de gravar o comprimento. Foram comparados 187 casos contra cada referência (portátil e nativa anterior). A ligação sem scopes.c continua falhando nas três entradas. O inventário M0 foi regenerado após a revisão do roadmap.

Em 01/01/2027, o candidato 264 integrou a proposta de 010d5eb e removeu o despacho por linha do host nativo. Em 41 arquivos, 187 comparações de status, saída e erro coincidiram com cada referência (portátil e nativa anterior). Passaram as suítes de máquina, JSON nativa e portátil, os testes de falhas de alocação e a auditoria de geração. O objeto ainda importa três funções C. A reconstrução local reutilizou componentes validados e não comprova M10-E.

O [PR #71](https://github.com/RagnorEsper/AILIG/pull/71) entrou em main após [25 verificações de bootstrap](https://github.com/RagnorEsper/AILIG/actions/runs/53045094290). A etapa seguinte agrupa as consultas de assinatura dos planos 196 e 197.

A leitura CIR passou a reservar os blocos de todas as funções em uma única operação pelo plano 134. O teste direto cobre aridades inválidas, excesso de memória e intervalos com vários blocos.

## Linha principal e módulos de memória — 2026-12-31

O plano 134 reserva a arena da fonte em uma operação e calcula os intervalos e contagens antes da materialização. Os testes cobrem 256 e 257 operações, função incompleta e excesso do orçamento de blocos.

O plano 134 aplica o nome do módulo e os indicadores unit e bool. Os testes cobrem 260 combinações de comprimento e indicadores, além de uma entrada truncada.

O modo 3 do plano 244 normaliza a fonte em região própria. O teste direto cobre 1.364 sequências de um a cinco bytes com texto, CR, LF e NUL.

O plano 192 inicializa o módulo ou a área escalar. A validação de cell_mark passou de 20 para 19 pontos de alocação. Registros dispensam ambas as áreas.

O plano 219 libera em conjunto o índice de linhas, a fonte normalizada, a arena de blocos e o módulo. A validação de cell_mark cobre 20 falhas de alocação e uma nova tentativa.

O plano 192 passou a avançar a sequência e controlar a fase de publicação. O executor libera a representação canônica após a comparação.

O plano 134 passou a selecionar o decodificador de terminadores do plano 204. O teste direto verifica o empacotamento e a preservação das posições das linhas.

O fluxo passa a usar `main` e branches temporárias. O [PR #68](https://github.com/RagnorEsper/AILIG/pull/68) concentra a integração da antiga linha de desenvolvimento. Os [planos 262 e 263](../bootstrap/native-module-semantics.txt) migram a busca de tipos dos parâmetros e a ordem de emissão. O emissor reutiliza o índice da função de entrada validado pelo plano 259 no modo nativo. Os testes do plano 263 verificam também a rejeição de blocos com três saídas ou argumentos em excesso em qualquer uma das duas saídas. O plano 263 coordena também o fechamento de cada função e a inserção do hash do corpo CIR. A ligação ainda exige três funções do host C.

## Organização em 30/12/2026

A revisão das 72 branches identificou [68 pontas incorporadas](BRANCHES_2026-12-30.md). O PR #68 centraliza a integração. Os índices de trabalho passaram a registrar somente a orientação vigente.

O [contexto integral anterior](https://github.com/RagnorEsper/AILIG/tree/a6e8e274ba7a719b558cc8f95d8e4c353604179e/project_memory) e o [diário técnico do roadmap](https://github.com/RagnorEsper/AILIG/blob/a6e8e274ba7a719b558cc8f95d8e4c353604179e/AILIG_RESEARCH_AND_ROADMAP.md) permanecem disponíveis por SHA. Instruções antigas abaixo descrevem a revisão da época. Para continuar, usar a [retomada atual](RECOVERY_PROMPT.md).

## Integração em develop — 2026-12-30

A cadeia #45–67 foi conferida por SHA. O trabalho local baseado em ba26be0 foi integrado sobre 919d786. O plano 261 substitui o laço C de análise por bloco e função, preservando a ABI V5.

M10 segue aberto com três imports C. Ver [integração e CI](INTEGRATION_2026-12-30.md) e [evidência funcional](../bootstrap/native-module-semantics.txt).

A árvore inicial veio de `2b15ba06f61f91c275e9a054371f335a25d33a83`
em RagnorEsper/CDBOS-Parallel. Os aceites M0–M3 preservam referências
ao repositório de origem. O [aceite do M4](../docs/AILIG_M4_ACCEPTANCE.json)
registra o candidato para Linux x86-64. A [revisão de estabilidade](../ailig/adr/0023-value-origin-and-scalar-admission.md)
de 15/12/2026 corrige a identidade dos operandos e a admissão na toolchain.

15/12/2026 · Integração de #4 e #3, nesta ordem. A partir de `dfa061b`, a [nova etapa](../ailig/adr/0025-shared-sc-oracle.md) testa compartilhamento sequencialmente consistente.

15/12/2026 · Projeção estruturada de tarefas SeqCst e simulação de RAM volátil e MMIO em Python e Rust.

15/12/2026 · Simulação DMA em Python e Rust, paridade de recibos e verificação no pacote instalado.

O M5 inclui [interrupções DMA simuladas](../ailig/adr/0028-dma-irq.md) em Python, Rust e no pacote instalado.

O plano passou a incluir M10 e M11. O M5 ganhou simulação de filas DMA concorrentes e prioridade por vetor em Python e Rust.

O M5 passou a comparar as observações de duas tarefas nativas com o modelo TSO em x86-64.

O M5 integrou chamadas com empréstimo e saltos incondicionais à geração de tarefas atômicas a partir do CIR de memória.

O M5 passou a especializar desvios por argumento e a verificar junções no CIR compartilhado, inclusive em caminhos inativos.

O M5 passou a explorar desvios por observação atômica e a comparar os resultados com uma referência C11 independente.

O backend x86-64 também emite objetos com um desvio dinâmico por tarefa, validados contra o explorador TSO.

O M5 passou a preservar observações anteriores em desvios aninhados e a emitir chamadas sucessivas validadas pelo modelo TSO.

O M5 integrou comparações de duas origens no explorador TSO, no backend x86-64 e no teste do pacote instalado.

O M5 passou a verificar a origem de referências devolvidas por funções internas no backend Linux x86-64.

O M5 passou a propagar referências selecionadas em execução por chamadas aninhadas, saídas e junções no backend de pilha x86-64.

Em 16/12/2026, o M5 incorporou paginação, invalidação da TLB e tratamento de falhas no simulador Python e no CLI Rust.

Em 16/12/2026, o PR #5 acrescentou a extensão de plataforma, testes de frames, isolamento e inspeção de instruções privilegiadas.

M5 concluído no PR #5 em 16/12/2026. O [registro de aceite](../docs/AILIG_M5_ACCEPTANCE.json) distingue testes nativos, inspeção e simulação.

Em 16/12/2026, o M6 passou a gerar e inspecionar ELF64 estático e observar o resultado 84 em um carregador de laboratório.

O PR #6 registrou o aceite experimental do M6 na implementação `1664b87`. A validação cobre a imagem no carregador Linux x86-64.

Em 16/12/2026, o M7 incorporou chamadas, desvios, repetição, replay e diário de quota para efeitos hosted.

Em 16/12/2026, o PR #7 incorporou Flow 0.5 com coleções, memória local, serialização e importações hosted.

Em 16/12/2026, o M7 ganhou provedores de uso único com cancelamento, timeout, revogação e replay.

Em 16/12/2026, o PR #7 incorporou compilação e replay Rust de Flow 0.5 e verificação antes e depois do despacho.

Em 16/12/2026, o M7 incorporou despacho nativo dos cinco efeitos, cancelamento cooperativo, reserva persistente e recuperação offline.

Em 16/12/2026, o M7 incorporou admissão assinada, conclusão assíncrona, auditoria e teste de recuperação após interrupção do processo.

No teste de interrupção do PR #7 o socket aceito passa explicitamente ao modo bloqueante com timeout, inclusive no Windows (WSAEWOULDBLOCK em ced3a6a).

M7 aceito no [escopo Flow 0.5](../docs/AILIG_M7_ACCEPTANCE.json) com conferência da CI do PR #7. O próximo marco é o M8.

Revisão após `12037e7` no PR #7. Preservadas as evidências históricas.
Adicionados testes de regressão aos fluxos de conformidade e às fixtures de M3 e M4.
As edições locais agora preservam a estrutura compilada.

M8 sobre 2ba7606 · Transações em memória com rejeição de revisão obsoleta e falha integral se um módulo não compilar.

M8 · Seleção comportamental de transações, abstenção e replay de relatórios.

M8 · Integração com o linker 0.3 para provedores diretos e teste de execução no consumidor.

M8 — Adicionados recibos de renomeação privada e testes de permutas, chamadas e rejeições.

M8 parcial — Replay e reversão em memória de até 16 renomeações em lote disponíveis em Python.

M8 — O comando rename do ailig-graph produz snapshots e recibos comparados com Python.

M8 — Replay e reversão de históricos em Rust com testes diferenciais contra Python.

M8 — Ligação transitiva em memória com intermediários fixos, revalidação após edição e teste de execução em quatro módulos.

M8 — Ligação direta e transitiva em Rust validada contra Python antes e depois de edições.

M8 — Comandos Rust apply_cfg e apply_linked com validação de escopo, revisão e recibos comparados com Python.

M8 — Seleção, abstenção e verificação de reparos por exemplos em Python e Rust para módulos independentes.

M8 — Reparo vinculado em Python e Rust com exemplos obrigatórios do consumidor e das folhas e verificação do relatório.

M8 — Transferência de grupos privados entre módulos em Python com verificação do recibo. Implementação nativa da transferência em Rust pendente.

M8 — Implementados move_private e verify_move em Rust com testes diferenciais de ida e volta, limites de chamadas e adulteração.

M8 — Edição e verificação de exportações em Python e Rust para módulos independentes. Integração com consumidores pendente.

M8 — Edição atômica e verificação de exportações em vários provedores, com religação e comparação do consumidor em Python e Rust.

M8 — Avaliação de cinco tarefas com candidatos fixos, controles de regressão e evidência reproduzível. Medição com modelos e tokenizadores ainda pendente.

M8 — Classificador local com BPE avaliado em 18 instruções. Verificação reproduzida no pacote Linux x86-64. Avaliação com LLM pendente.

M8 parcial — Projeção auditável no repositório com verificação de origem, efeitos diretos e destinos. Comparação completa adiada para depois do M9 e da revisão M0–M9.

M8 — Projeção nativa, verificação de recibos e comparação com Python no pacote Linux x86-64 validadas em instalação temporária.

M8 — Diagnósticos estruturados e verificação por recompilação em Python e Rust. Corrigida a classificação de variáveis desconhecidas em return no Rust.

M8 — Sete verificações de reparos no pacote, quatro edições aceitas e três abstenções. Instalação Linux x86-64 validada.

M8 aceito no escopo experimental de grafos puros Linux x86-64 em ab5b67cfbce9b30963f14d5f9b560dd73a8c2def. Evidências em docs/AILIG_M8_ACCEPTANCE.json. M9 em andamento. A promoção normativa e a distribuição pública continuam bloqueadas.

- 17/12/2026 — M9. Adicionado independence ao smoke do pacote e verificada a repetibilidade do relatório no Linux.

- 17/12/2026 — M9. Verificação do ZIP baixado por revisão, alvo e digest em job separado, com relatório por plataforma.

- 17/12/2026 — M9. Conferidos os dois pacotes da execução 50101793756. Adicionados guia instalado e inspeção ELF/PE.

- 17/12/2026 — M9. Medidos check, build, exec e ELF. Adicionado ensaio Linux em contêiner sem rede.

- 17/12/2026 — M9. Conferido o artefato 17141636181. Comparados os pacotes Linux 54b924ad e eaddd086 em três cargas com desvios.

- 17/12/2026 — M9. Adicionada referência instalada de inteiros e corrigidos dois erros de diagnóstico de intervalo no Rust.

- 17/12/2026 — M9. Adicionados casos estruturados e Unicode e relatório instalado por plataforma.

- 17/12/2026 — M9. Acrescentados 45 casos de memória e 704 escalonamentos simulados em 16 cenários Linux.

- 17/12/2026 — M9. Adicionados 31 testes de efeitos e quatro chamadas ELF com verificação de registradores, retorno e flag de direção.

- 17/12/2026 — M9. Exercitadas 33 chamadas de agregados e oito mutações negativas da rotina de referência Linux x86-64.

- 17/12/2026 — M9. Implementada emissão de registros e opções com validação de alinhamento, sobreposição e preenchimento. Cobertura de rejeição com UD2.

- 17/12/2026 — M9. Comparadas 128 execuções nativas com o interpretador em quatro programas de registros aninhados.

- 17/12/2026 — M9. Adicionadas chamadas de registros com áreas de pilha separadas, limite de expansão e comparação nativa com o interpretador.

- 17/12/2026 — M9. Integrada a verificação conjunta de pacotes, inventários, licenças e evidências Linux e Windows.

M9 — Verificador offline em `ailig.packaging.signature`. Linux e Windows testados com chave Ed25519 temporária sobre o candidato a7c0a00. Pendentes a assinatura oficial e a revisão do runtime.

M9 — Candidato d47975f conferido com os artefatos da execução 50179827293. A coleta agora compara as importações de dez executáveis com as referências em docs/m9. Revisão dos componentes estáticos e transitivos pendente.

M9 — Coleta de closure.json nos dois hosts de CI. O candidato exige o grafo transitivo das importações ordinárias de cada pacote. Componentes estáticos e cargas opcionais têm escopo separado.

M9 — Revisão transitiva de carregamento concluída nos dez executáveis da revisão 82a57f9. Evidências em docs/m9/82a57f9. A CI dos pacotes passou e o candidato foi reproduzido. Restam componentes estáticos, cargas opcionais e assinatura oficial.

M9 — Mapas de vinculação, avisos do Rust e rastreamento de cargas por executável em runtime.json. A assinatura oficial segue reservada para distribuição.

M9 — A coleta identifica os arquivos estáticos por origem, versão e hash e registra caminhos relativos das bibliotecas carregadas nos testes.

M9 — Revisão técnica dos componentes estáticos e cargas observadas concluída para os dez executáveis de 5ed4010. Evidências em docs/m9/5ed4010. Oito jobs dos pacotes aprovados. Assinatura e revisão de redistribuição ficam para a preparação pública.

M9 — verify-installed compara a instalação com o ZIP fixado antes e depois da execução isolada. Guia de migração e matriz de suporte em docs/AILIG_M9_INDEPENDENCE.md.

M9 — Atualização e reversão Linux até a50f52f verificadas com duas origens e quatro projetos. Evidências e controle de recursos em docs/m9/a50f52f. CI 50197249171 aprovada em Linux e Windows, com 24 execuções por alvo entre CLIs distintas.

M9 — Migração 0.2 cobre reabertura após edição e renovação do selo, detecção de regressões e rejeição de artefatos e argumentos inválidos.

M9 — CI de transferência de artefatos estruturados entre Linux e Windows, com 16 execuções por sentido e validação prévia dos hashes.

M9 — O fluxo de portabilidade compara respostas completas nos dois sentidos, incluindo falhas de argumentos e hashes de execução. A comparação exige dois destinos distintos e 16 artefatos por destino.

M9 — Relatórios Linux e Windows da execução 50198741765 arquivados. Conferência offline com python -m tools.m9.evidence e comparação da CI com a referência de 64 respostas.

M9 — Avaliador tools/m9/installed.py e jobs external para repetir a suíte distribuída sem checkout nos dois sistemas.

17/12/2026 · M9 aceito tecnicamente para os pacotes a50f52f do PR #9 com validação externa no PR #10. A execução 50200525715 repetiu a suíte distribuída em Linux GNU e Windows MSVC sem checkout e confirmou a comparação das 64 respostas. Publicação continua separada.

18/12/2026 · Revisão M0–M9. Conferidos os registros de aceite e corrigidas a comparação de valores JSON, a validação dos mapas de origem, a cópia da matriz de perfis e a resolução de dependências do fuzzing. Adicionados controles de regressão e verificação offline na CI.

18/12/2026 · As nove verificações do PR #11 passaram em `315ee5f`. O primeiro piloto em Linux x86-64 validou 72 casos em quatro linguagens e registrou 336 amostras de processo. Os 100 controles de manutenção geraram 300 solicitações para avaliação futura. Nenhuma inferência externa foi medida.

18/12/2026 · A sessão Codex registrou 30 respostas antes da execução. Houve duas rejeições por destinos idênticos de branch e três abstenções corretas. Após as correções os dois executores concordaram em 2.392 verificações cada. Enunciados e respostas têm contagem local reproduzível.

18/12/2026 · Planejamento pós-M9 revisado à luz dos PRs #11–#13. O diagnóstico de execução e a ampliação do corpus podem avançar juntos. Compactação e otimização passam por comparação com controles.

## 18/12/2026 · Perfil de execução

A [etapa 1A](../docs/benchmarks/PHASES.md) mediu quatro tarefas em processos novos no Linux. A remoção experimental de uma cópia do resultado preservou as saídas do piloto. Faltam medições no mesmo processo e no backend nativo quando aplicável.

## 18/12/2026 · Reutilização do processo

O [ensaio com 96 pares](../docs/benchmarks/PHASES.md) comparou uma e seis chamadas no mesmo binário isolado. A referência continua congelada.

## 18/12/2026 · Execução nativa

O [ensaio nativo](../docs/benchmarks/PHASES.md) reproduziu os 72 valores com núcleos escalares e laço C. O banco exigiu uma conversão experimental. Antes de integrá-la, ampliar os testes da conversão e validar o contrato de traps. A passagem nativa de lotes por array continua em aberto.

## 18/12/2026 · Arrays nativos experimentais

O [ensaio com arrays](../docs/benchmarks/PHASES.md) validou 192 lotes nativos, 36 chamadas inválidas e 128 entradas adicionais de conversão. Próximo passo técnico — medir os dois modos de lote em pares e revisar a ABI antes de integrar.

## 18/12/2026 · Comparação de lotes e revisão de ABI

O [diagnóstico 1A](../docs/benchmarks/PHASES.md) foi concluído para o piloto Linux. Os 288 pares de tempo não mostraram vantagem repetível dos arrays. Manter a ABI experimental isolada durante a etapa 1B.

## 18/12/2026 · Manutenção acumulada

O [controle da etapa 1B](../docs/chain/README.md) passou em 100 versões acumuladas, 600 casos nos executores Python e Rust e 100 reversões. Das 100 edições, 72 apenas ampliam um limite. A próxima entrega deve cobrir dependências entre módulos e alterações de interface em escala maior.

## 18/12/2026 · Projeto com dependências

A [máquina de duas instruções](../docs/modules/README.md) cobre 918 linhas, 11 módulos, migração de interface e reversão. O vinculador aceitou três chamadas sem importação válida. Priorizar a integração da correção de Python e Rust com regressões e preservar a referência dos ensaios. Depois ampliar a escala e as dependências transitivas.

## 18/12/2026 · Vinculadores e escala Unicode

A correção de importações está integrada aos vinculadores Python e Rust nesta revisão. O [classificador Unicode](../docs/modules/README.md) atingiu 9.554 linhas em 13 módulos com 26 casos pareados. A próxima escala é de aproximadamente 50 mil linhas, com atenção às dependências transitivas e aos limites de recursos.

## 18/12/2026 · Escala de 50 mil linhas

O [projeto Unicode de 50.875 linhas](../docs/modules/README.md) cobre 22 módulos, 17 dependências transitivas e oito cenários de resolução. As três escalas de desenvolvimento foram atingidas. A etapa 1B ainda precisa de manutenção entre módulos com tarefas reservadas e evolução funcional das quatro famílias.

## 18/12/2026 · Manutenção do banco em memória

O [banco em memória](../docs/bank/README.md) passou por cinco versões com consulta por chave, atualização condicional, quota e cancelamento. Foram 265 casos, quatro controles negativos de vinculação e quatro restaurações. A próxima entrega é a descompressão de fluxos com testes de ida e volta. Ainda faltam o interpretador com variáveis e erros, saltos na máquina virtual e tarefas reservadas independentes.

## 18/12/2026 · Fluxos RLE

A [compressão incremental](../docs/stream/README.md) cobre codificação e decodificação de símbolos de quatro bits, 66 testes de ida e volta e 22 fluxos inválidos. O adaptador Python mantém o estado entre chamadas. A próxima entrega é o interpretador com variáveis e erros. Restam saltos na máquina virtual e tarefas reservadas independentes.

## 18/12/2026 · Interpretador de atribuições

O [interpretador de atribuições](../docs/interpreter/README.md) executou 174 instruções em 13 programas. Os 49 erros preservaram as variáveis. A próxima entrega é a máquina virtual com saltos e pilha. Permanecem pendentes as tarefas reservadas independentes.

## 18/12/2026 · Máquina virtual com saltos e pilha

A [máquina virtual](../docs/stackvm/README.md) executou 339 programas com saltos e pilha, limitada a oito bytes de código e 32 passos. As quatro famílias têm controles de desenvolvimento. Para concluir a etapa 1B, separar tarefas inéditas de manutenção entre módulos, fixar os critérios e os hashes antes das respostas e reservar os casos de avaliação.

## Manutenção entre módulos · Ensaio controlado

A [avaliação de manutenção](../docs/maintenance/README.md) validou quatro etapas cumulativas sobre 131 entradas, com duas correções na segunda etapa, quatro incompatibilidades rejeitadas e três reversões. A autoria foi compartilhada entre tarefas e respostas. Manter a avaliação independente pendente e usar novos casos reservados. A comparação de contexto da etapa 2B já pode começar.

## 2026-12-19 · Seleção de contexto

O [piloto 2B](../docs/context2b/README.md) reproduziu 100 reparos com alvo conhecido e reduziu em 26,70% os tokens locais de entrada frente à fonte completa. Prosseguir com localização automática entre módulos e medir tentativas e consumo por solução correta.

## 2026-12-19 · Contexto por função e avaliação 2C

A [seleção por função](../docs/context2b/README.md) economizou 19,93% na entrada local dos 100 reparos. Na etapa 2C com nomes neutros, acertou 12/12 contra 9/12 do recorte por bloco. Validar em tarefas inéditas entre módulos, com localização automática e novas tentativas.

## 2026-12-19 · Localização entre módulos

A [localização entre módulos](../docs/context2b/README.md) acertou 6/6 defeitos isolados com fonte completa. Comparar a seleção automática de dependências em defeitos combinados, incluindo custo das novas tentativas.

## 2026-12-19 · Falhas combinadas

O [ensaio de falhas combinadas](../docs/context2b/README.md) corrigiu 6/6 pares nas duas modalidades e reduziu o total registrado em 4,87% com seleção por testes de contrato. Avaliar defeitos inéditos fora da cobertura e o custo de recuperar contexto.

## 2026-12-19 · Recuperação antes da inferência

A [recuperação por testes de limite](../docs/context2b/README.md) identificou seis defeitos fora da cobertura inicial com economia de 6,20% no total registrado. Avaliar falhas simultâneas com cobertura parcial e medir novas tentativas reais.

## 2026-12-19 · Cobertura parcial

O [diagnóstico combinado](../docs/context2b/README.md) evitou quatro novas tentativas em quatro cenários de cobertura parcial e economizou 3,69% frente à fonte completa. Avaliar a estratégia em uma amostra independente com diferentes níveis de cobertura e medir também o tempo local.

## 2026-12-19 · Cobertura e tempo local

A [avaliação de cobertura](../docs/context2b/README.md) registrou 8,52% mais tokens com seleção após uma tentativa adicional. O mínimo opcional de dependências foi testado localmente. Validar a política em novas sessões com amostra externa antes de adotá-la por padrão.

## 2026-12-19 · Validação prospectiva da proteção

A [amostra reservada 2C](../docs/context2b/README.md) validou a proteção em 19 chamadas reais, com 6/6 acertos iniciais e 3,35% menos tokens que a fonte completa na modalidade protegida. Manter o mínimo opcional. Próximo passo: validar em outro sistema, com casos de autoria externa e quantidade de dependências desconhecida.

## 2026-12-19 · Vetores externos e cobertura explícita

O [ensaio de símbolos da RFC 4648](../docs/context2b/README.md) comparou quatro estratégias sem informar o número de defeitos. A indicação de cobertura integral reduziu o total observado em 3,86% frente à fonte completa. Repetir com ordem aleatória e medir tempo total antes de generalizar. A reprodução por terceiros permanece pendente.

## 2026-12-19 · Critério de conclusão

A reprodução independente por terceiros é requisito final obrigatório e permanece pendente. O desenvolvimento pode continuar conforme a seção 6 do roadmap.

## 2026-12-19 · Duração e reutilização local

A [comparação aleatória](../docs/context2b/README.md) economizou 2,76% em tokens e levou 21,14 s adicionais. A reutilização opcional reduziu em 47,57% a preparação local em ensaio separado. Medir o tempo total com reutilização em sessões reais e alterações incrementais.

## 2026-12-19 · Reutilização em sessões reais

O [ensaio real do cache](../docs/context2b/README.md) preservou 12/12 respostas corretas e reduziu a preparação em 47,57%, com tempo total praticamente igual. Manter o cache opcional. Prosseguir com a avaliação de usabilidade dos diagnósticos G1 e G6.

## 2026-12-19 · Diagnósticos de desvios

O [ensaio G1 e G6](../docs/diagnostics/README.md) validou as quatro correções na primeira tentativa. A orientação é opcional e preserva o compilador. Retomar a sequência de manutenção de 1B com mudanças cumulativas e reversão.

## 2026-12-19 · Manutenção de instruções compostas

A [segunda sequência cumulativa](../docs/fused/README.md) passou em 100 alterações de lógica, 100 reversões recompiladas e 1.592 casos por implementação. Próxima etapa: ampliar as migrações de interface com regressões entre módulos.

## 2026-12-19 · Migrações de interface

As [migrações de interface](../docs/fused/README.md) cobrem 11 alterações, 20 combinações incompatíveis e 11 reversões, com 926 casos por implementação. A próxima etapa é avaliar a decisão de pedir esclarecimentos diante de especificações incompletas.

## 2026-12-19 · Consolidação

Os PRs #5 a #43 formam uma sequência até `4d53441`. O plano de outubro e
o handoff de dezembro ficaram no histórico Git dessa revisão. O [estado](CURRENT_STATE.md)
e o [plano pós-M9](ROADMAP.md) concentram as orientações atuais.

## 2026-12-19 · Esclarecimentos

O [controle de esclarecimentos](../docs/clarify/README.md) validou 308 decisões determinísticas e 328 casos por executor. O próximo passo é reservar tarefas distintas antes de coletar respostas de modelos.

## 2026-12-19 · Piloto de localização

O [piloto Codex](../docs/clarify_live/README.md) registrou 30/30 decisões corretas e 429.580 tokens, com 120 eventos de erro intermediários. A próxima comparação exige novos itens pareados entre linguagens e identificação do modelo.

## 2026-12-19 · Preparação do compilador

O [reconhecedor incremental](../bootstrap/README.md) em AILIG aceita identificadores e inteiros decimais. A próxima etapa é delimitar lexemas no fonte e registrar a posição dos erros.

## 2026-12-19 · Fluxo léxico estruturado

A função `scan` separa lexemas em assinaturas e corpos de funções e informa erros por deslocamento em bytes. A próxima etapa é reconhecer o cabeçalho de versão e literais entre aspas.

## 2026-12-19 · Cabeçalho e literais

O analisador reconhece o cabeçalho canônico de versão e literais com escapes JSON. A próxima etapa é validar os conteúdos de char e bytes e as sequências UTF-8.

## 2026-12-19 · Validação de literais

O [validador de literais](../bootstrap/value.ailig) verifica UTF-8, escapes, escalares char e Base64URL canônico com limites de capacidade. A próxima etapa é reconhecer declarações e associar tipos aos literais no parser.

## 2026-12-19 · Declarações de literais

O [parser de declarações](../bootstrap/declaration.ailig) associa literais de let a char, bytes e string, incluindo a capacidade. A próxima etapa é ampliar o suporte a declarações com inteiros e booleanos.

## 2026-12-19 · Declarações escalares

O parser de let valida bool e os dez tipos inteiros de 8 a 128 bits. A próxima etapa é reconhecer assinaturas de funções, parâmetros e tipos de retorno.

## 2026-12-19 · Assinaturas de funções

O [parser de assinaturas](../bootstrap/README.md) reconhece fn e export fn, parâmetros únicos em ordem e tipos de retorno simples. A próxima etapa é verificar os parâmetros do bloco de entrada contra a assinatura.

## 2026-12-19 · Compatibilidade do bloco de entrada

A [validação do bloco de entrada](../bootstrap/README.md) confere quantidade, ordem e tipos dos parâmetros e retornos diretos de parâmetros. A próxima etapa é incluir declarações locais e validar seu uso no retorno.

## 2026-12-19 · Valores locais no bloco de entrada

O [bloco de entrada](../bootstrap/README.md) aceita declarações locais com literais e retorno de parâmetros ou valores locais. A próxima etapa é validar operações aritméticas tipadas com operandos já declarados.

## 2026-12-19 · Aritmética inteira no bloco de entrada

O [parser do bloco de entrada](../bootstrap/README.md) valida operações aritméticas inteiras entre parâmetros e valores locais. A próxima etapa é validar comparações inteiras e expressões booleanas.

## 2026-12-19 · Comparações e operadores booleanos

O parser aceita comparações de inteiros e operações booleanas encadeadas. A próxima etapa é validar operações bit a bit e deslocamentos com os tipos definidos pelo compilador.

## 2026-12-20 · Operações bit a bit e deslocamentos

O parser valida operações bit a bit e deslocamentos com distância u32. A próxima etapa é reconhecer conversões explícitas entre tipos inteiros.

## 2026-12-20 · Conversões de inteiros

O parser valida conversões explícitas entre inteiros nos três modos do compilador. A próxima etapa é reconhecer chamadas diretas e verificar argumentos e retorno contra as assinaturas declaradas.

## 2026-12-20 · Chamadas diretas

O parser valida chamadas diretas a funções declaradas, incluindo ordem, quantidade e tipos dos argumentos e tipo de retorno. A próxima etapa é reconhecer saltos entre blocos e conferir os argumentos do destino.

## 2026-12-20 · Saltos e desvios condicionais

O [módulo de fluxo](../bootstrap/flow.ailig) valida jump e branch isolados, incluindo destinos, argumentos e condições. A próxima etapa é integrar os terminadores ao corpo de funções com múltiplos blocos e verificar ciclos e alcançabilidade.

## 2026-12-20 · Integração de funções com múltiplos blocos

O [teste integrado](../tools/bootstrap/test_graph.py) valida funções com múltiplos blocos. O [módulo de grafo](../bootstrap/graph.ailig) detecta ciclos e blocos inacessíveis com a pilha mantida em Python.

## 2026-12-20 · Módulos e grafo de chamadas

O [validador experimental de módulos](../tools/bootstrap/test_module.py) verifica assinaturas, exportações, ordem dos nomes e ciclos de chamadas diretas no perfil pure. A busca cobre também funções privadas desconectadas.

## 2026-12-20 · Reconstrução parcial nativa

A [reconstrução parcial](../bootstrap/hosted-linux.json) reproduziu seis componentes em duas séries de três passagens. O teste estático isolado repetiu 12.009 transições. O M10 continua aberto. O controlador saiu dos testes e a CLI experimental valida arquivos. O CIR e a emissão ainda exigem Python.

## 2026-12-20 · Leitura nativa e armazenamento de tokens

O [leitor estático](../tools/bootstrap/storage.c) usa C e AILIG para ler e indexar até 1 MiB por fonte nas passagens 2 e 3. Os seis arquivos passaram em isolamento sem Python ou Rust. A compilação completa ainda requer Python.

## 2026-12-20 · Escopos e grafos nativos

O [controlador nativo de escopos](../tools/bootstrap/scopes.c) indexa símbolos, funções e destinos e mantém a pilha de travessia com transições em AILIG. Testes com 4.096 símbolos, 20.001 nós e execução estática isolada.

## 2026-12-20 · Registros e adjacências nativos

A partir de 528c5af, o controlador envia as declarações e arestas ao código C
na ordem da fonte. O teste independente cobre cópia dos parâmetros, linhas
vazias, rejeição de arestas fora de ordem e ciclos em componentes privados.
Teste local no Windows com adaptação de ABI e ELF estático sob emulação.
A reprodução isolada em Linux e a atualização do relatório continuam pendentes.

## 2026-12-20 · Índice nativo de funções e blocos

A partir de dd5bb5e, a validação e a geração de CIR compartilham os limites
calculados em C. Comparação local com o controlador anterior em 1.000 casos
e com o compilador de referência nos seis componentes. ELF estático testado
sob emulação. A execução isolada em Linux e a CI permanecem pendentes.

## 2026-12-20 · Entrada direta de AILTOK01 no índice

A partir de 3940973, a biblioteca de escopos decodifica o fluxo do leitor.
Os seis componentes produziram CIR idêntica pelos dois caminhos no Windows
com adaptação de ABI. O teste estático passou sob emulação de ELF x86-64.
A reprodução isolada em Linux e a CI seguem pendentes.

## 2026-12-20 · Eventos de blocos no índice nativo

A partir de 86f1c53, a biblioteca de escopos prepara os eventos de corpo
e separa os terminadores de fluxo. As sequências dos 557 blocos dos seis
componentes coincidiram com a referência Python no Windows com adaptação
de ABI. O teste estático passou sob emulação. Linux isolado e CI pendentes.

## 2026-12-20 · Validação nativa de jump e branch

A partir de c7dfad8, o controlador C consulta os símbolos e assinaturas,
executa flow.ailig e registra os destinos somente após o aceite completo.
Os 310 casos de fluxo coincidiram com a referência Python no Windows com
adaptação de ABI. ELF estático aprovado sob emulação. Linux isolado e CI pendentes.

## 2026-12-20 · Assinaturas de funções e blocos

A partir de 68b46cf, o controlador C consulta os cabeçalhos indexados e
grava as assinaturas aceitas por declaration.ailig. Os 180 casos de teste
coincidiram com a referência Python no Windows com adaptação de ABI.
ELF estático aprovado sob emulação. Linux isolado e CI pendentes.

## 2026-12-20 · Corpos de funções no controlador nativo

A partir de cd8f27a, o controlador C valida os blocos, os escopos locais,
os literais, as operações, as chamadas e os retornos dos módulos. Os 102
casos de corpos de funções foram exercitados também pelo caminho de módulos
no Windows com adaptação de ABI. ELF estático aprovado sob emulação.
Linux isolado e CI pendentes.

## 2026-12-20 · Validação de módulos no leitor estático

A partir de 285f2ab, o leitor aceita --validate e usa module.ailig para
validar a ordem e as exportações. Onze casos de módulos coincidiram com
a referência no Windows com adaptação de ABI. O ELF estático validou os
seis componentes sob emulação x86-64. Linux isolado e CI pendentes.

## 2026-12-20 · Geração nativa de CIR escalar

A partir de 94101fd, o leitor com --cir e a biblioteca nativa geram CIR
estruturada 0.3 para bool, u32 e u64. Os seis componentes produziram os
mesmos bytes do compilador de referência no Windows com adaptação de ABI
e no ELF estático sob emulação x86-64. A validação independente da CIR e a
emissão de assembly ainda usam Python. Linux isolado e CI pendentes.

## 2026-12-20 · Validação independente da CIR escalar

A partir de 511412b, --check-cir verifica a CIR de entrada e --cir valida
o resultado antes de escrevê-lo. As seis CIR de referência foram aceitas
pelo ELF sob emulação. Onze alterações de identidade ou semântica foram
rejeitadas pelos validadores nativo e Python no Windows com adaptação de ABI.
Linux isolado e CI pendentes.

## 2026-12-20 · Assembly nativo do bootstrap x86-64

A partir de 93611d9, o executável anterior gera a CIR e o assembly das
passagens 2 e 3. Na verificação local, duas séries de três passagens
produziram leitores ELF estáticos idênticos, com SHA-256
`60e769d0ff17902a43b3de9ec9eb0140dd9c527fb3795042b20ebe26153618a1`.
Foi usada compilação cruzada com Zig 0.13.0 para x86_64-linux-musl
(-O2 -g0 -static), com execução sob Unicorn e coordenação em Python.
A reprodução GNU em Linux isolado e a CI permanecem pendentes.

## 2026-12-20 · Reconstrução do subconjunto M10 em Linux isolado

A partir de 6315015, duas séries de reconstrução com GCC e GNU binutils
produziram quatro executáveis idênticos nos estágios 2 e 3. Na VM Linux
x86-64 sem rede, Python ou Rust, o estágio 1 e os quatro resultados passaram
pelos seis módulos e rejeitaram uma chamada recursiva. O [registro](../bootstrap/native-linux.txt)
inclui os hashes dos fontes e dos artefatos. O controlador ainda usa C
e a cobertura se limita ao subconjunto escalar experimental. CI pendente.

## 2026-12-20 · Coordenação do módulo em AILIG

A partir de 448b4c1, o cursor em AILIG controla a coleta de assinaturas
e a validação dos corpos. Em duas séries na VM Linux sem Python ou Rust,
os quatro leitores dos estágios 2 e 3 foram idênticos e cada um aceitou
seis módulos e rejeitou um ciclo. Evidência em bootstrap/native-linux.txt.
CI remota pendente.

## 2026-12-20 · Coordenação dos blocos em AILIG

A partir de 59cd611, o cursor de módulo também coordena as declarações
e os corpos dos blocos, exige entry e solicita a análise do grafo.
C mantém as tabelas e executa a travessia. Os 23 testes locais passaram,
incluindo 1.000 casos diferenciais. Os quatro leitores reconstruídos na VM
Linux sem Python ou Rust foram idênticos (bootstrap/native-linux.txt).
CI remota pendente.

## 2026-12-20 · Travessia em AILIG

A partir de 54bdd0e, bootstrap.graph escolhe raiz, aresta, remoção do
quadro ou término. C mantém a pilha, as cores e os limites de acesso.
Os 24 testes locais passaram, incluindo 1.024 comparações com a referência
para todos os grafos dirigidos de três nós em dois modos de travessia.
Os quatro leitores reconstruídos em Linux sem Python ou Rust foram
idênticos (bootstrap/native-linux.txt). CI remota pendente.

## 2026-12-20 · Instruções de bloco em AILIG

A partir de f5df69c, o evento 32 de declaration.body determina o avanço
por bloco e a escolha entre retorno e transferência de controle. C ainda
prepara os tokens e coordena o despacho individual. Os 24 testes locais
passaram, incluindo 14 casos novos para o cursor. Os quatro leitores
reconstruídos em Linux sem Python ou Rust foram idênticos
(bootstrap/native-linux.txt). CI remota pendente.

## 2026-12-20 · Despacho de tokens em AILIG

A partir de cf4914b, o evento 33 de declaration.body escolhe a ação por
token. C ainda acessa as tabelas e separa componentes de operações.
Os 24 testes locais passaram, incluindo 20 casos de despacho. Uma
verificação local adicional comparou 67.584 combinações com a lógica
anterior sem divergência. Os quatro leitores reconstruídos em Linux
sem Python ou Rust foram idênticos (bootstrap/native-linux.txt).
CI remota pendente.

## 2026-12-20 · Controle de operações, desvios e CLI do M10

Base 2431189. AILIG passa a separar componentes de operações, selecionar
consultas de desvios e reconhecer opções da CLI. As 24 verificações locais
incluem 35 casos novos. Foram verificadas também 15.592 combinações de
bytes, posições, etapas e desvios. Duas séries na VM Linux sem Python ou
Rust produziram quatro leitores idênticos. O teste de cobertura separado
falhou nos cinco leitores para ambas as fontes e CIR de memória e registros.
O montador aceitou o assembly de referência. Ver bootstrap/native-linux.txt
e bootstrap/native-probes.txt. M10 aberto, CI remota pendente.

## 2026-12-20 · Memória de pilha e registros planos no M10

Base d0770bb. Eventos 35 e 36 de declaration.body validam transições
de memória e alinhamento de campos. O host C interpreta as formas
canônicas e reconstrói o CIR e a saída AMD64. Os quatro leitores das
duas séries foram idênticos e executaram os exemplos M4 e M9 na VM
sem Python ou Rust. O estágio inicial original ainda os rejeita.
Comparações locais cobriram as 64 combinações de larguras dos três
campos de m9_record_copy. Ver bootstrap/native-linux.txt e
bootstrap/native-probes.txt. M10 aberto, CI remota pendente.

## 2026-12-20 · Buffers do controlador

Base 2f55e7b. AILIG decide capacidades e intervalos. Os quatro leitores
reconstruídos na VM passaram nos limites de fonte e CIR, inclusive com um
byte excedente, e nos exemplos de memória e registros. Conferidas também
20.000 combinações de capacidade e intervalo. CI remota pendente.

## 2026-12-20 · Leitura de linhas em AILIG

Base baf94f9. A ação 55 separa linhas, comentários e espaços de pure 0.3.
Foram verificadas 1.285 transições e 120 entradas contra o leitor anterior,
incluindo bytes, posições e diagnósticos. Os 30 testes locais passaram.
Na VM Linux o primeiro boot falhou no temporizador virtual. O boot com
noapic completou as duas séries com quatro binários idênticos e testes
de limites, memória e registros aprovados. CI remota pendente.

## 2026-12-20 · Cursor léxico em AILIG

Base 821c167. A ação 63 de module.main decide o avanço e a emissão após
lexeme.scan. O host C mantém os limites de acesso e imprime diagnósticos.
Os 32 testes locais passaram. Foram verificados 131.072 pares de evento e
estado em duas posições e 120 entradas contra o leitor anterior. Para os
seis componentes atuais os dois leitores produziram os mesmos tokens, CIR
e assembly. As duas séries Linux com noapic produziram quatro leitores
idênticos, com testes de memória, registros e buffers aprovados.
M10 aberto e CI remota pendente.

## 2026-12-20 · Diagnósticos do leitor em AILIG

Base 9d446bb. A ação 71 de module.main monta sete mensagens fixas e os
diagnósticos léxicos. Os 33 testes locais passaram. Em 170 comparações
com o leitor anterior, as saídas, canais e códigos de retorno coincidiram.
Outros 10.000 descritores coincidiram com a formatação de referência.
A VM Linux sem Python ou Rust reconstruiu quatro leitores idênticos. Cada
um passou nos oito casos de diagnóstico e nos testes de memória, registros
e limites. Ver bootstrap/native-probes.txt. M10 aberto e CI remota pendente.

## 2026-12-20 · M10 a partir do M9 (base 3d12a00)

O M9 Linux verificado produziu os seis módulos com adaptação de símbolos.
A preparação usa Python fora da VM. Duas preparações deram o mesmo manifesto.
Ações 79 e 87 e evento 37 transferem decisões de diagnóstico, pilha e
instruções escalares para AILIG. Foram comparadas 170 entradas com o
leitor anterior. Ver bootstrap/native-linux.txt e bootstrap/native-probes.txt.

O M10 permanece aberto. A ligação sem controlador falha por ausência de
main e o emissor M9 rejeita Flow 0.5 hosted. Os testes negativos estão em
bootstrap/native-host.txt e bootstrap/native-flow.txt. A próxima etapa
requer suporte nativo a entrada de processo e E/S com buffers limitados,
além da migração dos trechos de CIR e emissão que ainda usam C.

## 2026-12-20 · Host Linux e Flow nativo (base e153cb2)

O host Linux x86-64 fornece main, E/S e reserva de fonte, CIR de entrada e tokens. O emissor experimental Flow 0.5 gera assembly com callbacks read e clock e replay de recibos verificados. A geração de Flow usa Python. A ponte reader_process, a validação de CIR e parte da emissão ainda usam C. M10 aberto. Ver bootstrap/native-host.txt e bootstrap/flow-linux.txt.

## 2026-12-20 · Controle da leitura (base 5a5d654)

O leitor Linux usa as ações 95 e 103 de AILIG e coordenação em assembly. O executável de tokens dispensa C e libc. O leitor completo ainda depende de layout_validate_tokens, layout_freestanding_source, layout_process_cir, free e strlen. Ver bootstrap/native-host.txt para as duas comparações de tokens e a auditoria. M10 aberto.

## 2026-12-20 · Leitura do CIR (base e5089d5)

A classificação dos valores JSON do CIR e os limites de profundidade, strings e números passaram para AILIG (ações 111, 119 e 127). A árvore e os separadores ainda são tratados em C. Comparação de layout_check_cir com a versão anterior em 1.488 entradas, incluindo os oito módulos válidos, cortes, mutações e bytes pseudoaleatórios. Nenhuma diferença de status. Ver bootstrap/native-linux.txt e bootstrap/native-probes.txt.

## 2026-12-20 · Estrutura do CIR (base da46009)

As ações 135 e 143 decidem a pontuação de objetos e listas e validam identificadores. A pilha de análise, a árvore e a comparação de chaves permanecem em C. O teste isolado tools/bootstrap/test_json.c verificou a sintaxe antes do esquema. Foram comparadas 1.488 entradas com a base sem divergência de status. Ver bootstrap/native-linux.txt e bootstrap/native-host.txt. M10 aberto.

## 2026-12-21 · Parser iterativo do CIR (base 7bdff26)

Ações 151 e 159 em bootstrap/module.ailig. Removida a recursão de cj_parse.
O teste test_json.c cobre ordem, prefixos, chaves vazias, escopos aninhados e
realocação. Passou com ASan e UBSan (detecção de vazamentos indisponível).
Em 20.000 comparações locais com a base, a aceitação coincidiu para um
objeto aninhado sob 0 a 35 listas e mutações de um byte, com repetições.
O ZIP Linux M9 do artefato 17181427249 passou na verificação de prepare_m9.py.
from_m9.sh confirmou CIR, assembly e binários idênticos nos estágios 1–3
das duas séries no mesmo ambiente Linux. SHA-256 do leitor
`c0d8b4dd9c18fd44ea57bad1670e7e835df501965332e3d95d6ebf18f22f4dd7`.
M10 aberto. Reprodução externa pendente.

## 2026-12-21 · Metadados da árvore CIR (base 972d290)

As ações 167, 175 e 183 coordenam os quadros, os intervalos e a capacidade.
O teste de nove nós detectou a ambiguidade do estado 4, corrigida com o
bit de objeto. test_json.c passou com ASan e UBSan sem checar vazamentos.
Comparação local com a base em 12.000 entradas geradas (semente 167,
metade sujeita a mutação): 7.858 aceitas e 4.142 rejeitadas, sem diferença
de aceitação, posição, bytes, tamanho da subárvore ou contagem nos nós aceitos.
from_m9.sh confirmou os três estágios nas duas séries locais com o ZIP M9.
SHA-256 do leitor: 2b8a242fe6a0dcb497166f7ba7371de0b1ed6060957bc14c1e9fcb124af53ec9.
O M10 permanece aberto.

## 2026-12-21 · Campos do esquema CIR (base 2c7ade3)

Ações 191, 199 e 207 para nomes, busca ordenada e deslocamento entre campos.
Em 12.000 consultas locais com semente 191, a forma e o índice retornado
coincidiram com a base (6.000 formas exatas e 4.866 buscas com resultado).
Os dois leitores aceitaram os seis componentes completos e rejeitaram
36 variantes com um campo da raiz removido. test_json.c passou com ASan
e UBSan sem detecção de vazamentos. O ZIP M9 verificado reproduziu os
estágios 1 a 3 nas duas séries locais. SHA-256 do leitor
`dfdb55840ed0ff2d645df8979b16bddad3d705a0a3628408efa1849cc4d01121`.
M10 aberto. A validação semântica continua parcialmente em C.

## 2026-12-21 · Tipos escalares e portas (base 4469a9f)

Eventos 38 e 39 de declaration.body. test_json.c passou na base e na
revisão, incluindo 192 alterações de um caractere nos identificadores
dos três tipos. A revisão passou com ASan e UBSan sem detecção de vazamentos.
O leitor da base reproduziu o assembly dos seis componentes novos.
Uma execução preliminar com alterações simultâneas de fontes foi descartada.
Duas preparações limpas com o ZIP M9 verificado e quatro séries locais
reproduziram os estágios 1 a 3. SHA-256 do leitor
`d7aedc4e88ff1b7a0f6c7a63f1a7937555753484dfc34ce49afb3bc23a2f8f42`.
M10 aberto. Registro de tipos e validação de assinaturas ainda usam C.

## 2026-12-21 · Tipos, emissão escalar e memória (base bbaae6b)

Os eventos 40–54 de declaration.body passam decisões de validação e
emissão para AILIG. O assembly dos seis componentes coincidiu com o
emitido pela base para o novo CIR. Dois ciclos de reconstrução com o ZIP
M9 reproduziram os estágios 1, 2 e 3. SHA-256 do leitor
`3842a1008c0da5c02714564958936ada66e416c567d9e1fec09d706ba84362eb`.
Os 25 testes de test_scopes, test_native e test_flow_amd64 passaram.
test_json.c passou com ASan e UBSan sem detecção de vazamentos.
Nos 37 exemplos .ailig, os três modos --validate, --cir e --asm coincidiram
com a base em código de saída e canais de texto. Em cada modo 2 foram
aceitos e 35 rejeitados. Isso mede regressão e evidencia cobertura parcial.

O [teste de memória](../bootstrap/native-buffer-audit.txt) registrou a
rejeição de referências de entrada e de vetor local. Os cinco leitores
aceitaram o controle de célula local. A ligação sem a ponte C falhou nas
três rotinas layout_*. M10 aberto, sem reprodução independente nesta etapa.

## 2026-12-21 · Vetores no backend de desenvolvimento (base 8454f9d)

O emissor x86-64 do checkout gerou objetos ELF idênticos por fonte e por
CIR para borrowed_cell, indexed_buffer e local_buffer. Testes executaram
índices 0 a 31, escrita em célula e vetor, vetor local de três elementos e
nove casos de interrupção por SIGILL. Foram verificadas rejeições de uso
após liberação, alocação sem liberação, quadro excessivo, falta de traps e
entrada de laboratório incompatível. Passaram 30 testes de bootstrap e
Flow, 41 testes do emissor M4 e o teste de links de continuidade.
O M9 distribuído permanece intacto. A reconstrução preservou o leitor
anterior. O suporte aos três exemplos no leitor nativo ainda está pendente.

## 2026-12-21 · Memória indexada nos leitores (base 3a1dc42)

As ações 53 e 55–57 de declaration.body e o host memory.inc integram
células emprestadas e vetores externos e locais. Os cinco leitores
reproduziram fonte para CIR e assembly por ambas as rotas em cinco
programas, com escrita indexada e vetor curto. O assembly foi executado
com nove interrupções previstas por leitor. A auditoria dos leitores
passou e a auditoria conjunta retornou 1 pela limitação do emissor M9.
Os 30 testes de bootstrap e Flow passaram, assim como matriz normativa,
inventário e links. Os três estágios coincidiram em duas séries. Ver
[hashes e resultados](../bootstrap/native-buffer-readers.txt). O teste
de ligação sem C ainda exige layout_freestanding_source, layout_process_cir
e layout_validate_tokens. M10 aberto.

## 2026-12-21 — M10, tabela de tipos

A leitura e a escrita da tabela de tipos e o cálculo dos deslocamentos passaram a AILIG. Sobre a base 365bbf2, 44 testes passaram, os cinco leitores foram idênticos e a compilação de desenvolvimento reproduziu o objeto e o leitor do estágio 1. A ligação sem o host ainda falha.

## 2026-12-21 — M10, origens de referências

Sobre 7d89176, os eventos 60 a 62 passaram a resolver intervalos de referências, comparar nomes e calcular a posição de escrita. Duas reconstruções limpas reproduziram o estágio 1 nos estágios 2 e 3. A auditoria dos leitores passou. A ligação sem host continua pendente.

## 2026-12-21 — M10, escrita indexada

Sobre dca113a, slot_write passou a indexar e gravar o vetor em AILIG. Os cinco leitores reproduziram o mesmo executável e aceitaram 255 operações com três parâmetros. Rejeitaram 256 pela fonte e pelo CIR. O ZIP M9 permaneceu inalterado.

## 2026-12-21 — M10, busca e emissão de vetores

Sobre 6ffd3ca, os eventos 64 e 65 passaram a controlar a busca e a seleção das instruções de vetor. Os cinco leitores e a compilação de desenvolvimento foram idênticos. A auditoria dos leitores passou. A ligação sem o host ainda falha nas três entradas layout, free e strlen.

## 2026-12-21 — M10, propriedade das saídas

Sobre 29ec7b7, os leitores passaram a transportar o comprimento do CIR e do assembly. Cinco leitores idênticos, 45 testes, 40 comparações com o adaptador portátil e 63 falhas de alocação simuladas. ASan e UBSan passaram com detect_leaks=0. O LeakSanitizer não funcionou sob ptrace. A ligação sem o host ainda falha em quatro símbolos layout.

## 2026-12-21 — M10, buffers e fechamento do CIR

Sobre 5173242, os cinco leitores foram idênticos. Os leitores anterior e atual produziram as mesmas saídas em 50 combinações de dez fontes e cinco modos. O teste de propriedade simulou 63 falhas de alocação. A ligação sem o host continua bloqueada pelas quatro importações layout.

## 2026-12-21 — M10, interfaces e corpos do CIR

Sobre 197ac4f, os três formatos passaram a compartilhar a finalização de interfaces e corpos. Os cinco leitores foram idênticos. As 50 comparações com a versão anterior preservaram as saídas. Quatro entradas cobriram 268 falhas individuais de alocação. A ligação sem C ainda exige quatro símbolos layout.

## 2026-12-21 — M10-A, memória das saídas

Sobre e991c86, o plano M10 foi dividido em cinco etapas. A entrada Linux passou de quatro para três importações layout. As cinco reconstruções do leitor coincidiram. Foram simuladas 268 falhas de alocação no modo dinâmico e 241 no modo emprestado. A ligação sem C ainda falha.

## 2026-12-21 — M10-A, temporários Linux

Sobre b599d70, o leitor passou a usar regiões temporárias nativas e a verificar a identidade do CIR sem copiar o documento inteiro. Os cinco leitores foram idênticos. As 50 comparações com o leitor anterior preservaram as saídas. Foram conferidos 136 hashes dos dez documentos com hashlib. A ligação sem C ainda aponta três importações.

## 2026-12-21 — M10-A, escopos e registros

Sobre 7b23d66, o armazenamento das tabelas Linux passou ao runtime nativo. A tabela de escopo aceitou 1.048.576 chaves sob limite de endereço de 192 MiB. As 50 comparações com a versão anterior preservaram as saídas e os cinco leitores foram idênticos. A ligação sem o host C ainda tem três importações.

## 2026-12-26 — M10-A, busca de símbolos e operações de bytes

Migramos o cálculo FNV-1a, o índice e as colisões para AILIG. O runtime Linux assumiu a busca nos baldes e 11 primitivas de bytes. Cinco leitores idênticos e 50 comparações iguais à base 2b98e07. A ligação ainda exige as três funções layout_*.

## 2026-12-26 — Leitor Linux sem libc

M10-A concluído para o runtime Linux x86-64. M10-B iniciado pelas ações 303, 311 e 319. Cinco leitores idênticos sem libc ou CRT. Nas 380 comparações com ed22b5b, saída, diagnóstico e status coincidiram. O objeto C continua necessário para as três funções layout_*.

## 2026-12-26 — M10-B, ordenação e grupos de dígitos

M10-B em andamento. Ações 327 a 351 para heap, dígitos e campos. Cinco leitores idênticos, 380 comparações com db3f5fd e 33 casos cruzados entre Python e Rust do pacote M9. As três funções layout_* continuam em C.

## 2026-12-26 — M10-B, formatos e campos da CIR

Ações 359 a 391 para seleção no heap, formatos e prefixos dos cinco campos de resumo. Cinco leitores idênticos. As 380 comparações com a2f04bb e as 380 com o adaptador portátil coincidiram. Passaram 38 casos cruzados de Python e Rust do M9. As três funções layout_* continuam em C.

## 2026-12-26 — M10-B, SHA-256 e documentos

Ações 399 a 447 para SHA-256 e 15 fragmentos canônicos. O leitor mantém as três dependências layout_* e não usa libc. Vetores independentes de SHA-256 e comparações de leitores verificam a migração. O estado, as constantes e a leitura dos blocos ainda usam C.

## 2026-12-26 — M10-B, SHA-256 e entradas diretas

M10-B em andamento. Constantes e preenchimento SHA-256 em AILIG. A expansão, rodada e soma têm entradas diretas; 2.048 estados de teste comparam as ações anteriores. O leitor usa três funções layout_* em C e ainda precisa do percurso e dos arrays de SHA-256 em C.

## 2026-12-26 — M10-B, nós escalares e planejamento M10.1

Decisão aprovada de separar otimização profunda no M10.1. M10-B avançou nas ações 471 a 503 para 39 formatos escalares, aridade, referências, portas e validação de bytes. Três funções layout_* continuam pendentes.


## 2026-12-26 — M10-B, composição M4/M9 freestanding

Base e61b15d. Migrados 79 formatos da fonte, CIR e assembly em memory.inc
e records.inc (ação 511), e os planos de resultado, entradas, efeito e
alocação das operações de memória (ação 519). Ver bootstrap/README.md e
bootstrap/native-output-host.txt. Os três símbolos layout_* permanecem
ligados ao controlador C. Próximo passo: percurso e acesso a tabelas e
arrays e estado SHA-256. Não antecipar a otimização profunda do M10.1.


## 2026-12-26 — M10-B, armazenamento de células e estado SHA-256

Base ebfe55b. Adicionadas cell_read/cell_write, usadas pelos valores dos
escopos e pelos resultados da API de registros. O SHA nativo usa um
vetor real de 258 u64 e as rotinas de slot para constantes, expansão e
estado persistente. A nova entrada shapermute executa a permutação dos
pares de cada rodada. O estágio zero ainda utiliza acessos C para iniciar
a tradução; os cinco leitores seguintes recompilam as quatro funções.
Os três símbolos layout_* permanecem. O host mantém percurso, endereços,
outros campos e composição dos bytes. Ver bootstrap/native-output-host.txt.


## 2026-12-26 — M10-B, assinaturas, grafo e buffers

Base a00d3eb. Intervalos de assinaturas (ação 535), tipos e resultados
acessados pelo ABI de células. Grafo com estado compactado (ações 11–15),
cores de dois bits e quadros u64. Ação 527 planeja tamanho e cópia do
formatador nativo. A interface CSR u32 e a semântica do leitor permanecem.
Ver bootstrap/native-output-host.txt. Três símbolos layout_* permanecem;
próximo passo: acesso CSR, endereçamento e percurso dos nós e bytes.


## 2026-12-26 — M10-B, células estreitas

Base 9ef3814. O recorte M4 aceita referências únicas a u8 e u32 com
carga/escrita e retorno escalar de mesma largura. Quatro auxiliares
gerados transferem acessos a CSR, baldes de escopo, comprimento de
nomes e bytes SHA-256. A ação 511 fornece 91 formatos; a semente
temporária mantém fallback C e os estágios seguintes ligam oito
auxiliares. Os três layout_* ainda dependem de C. M10.1 permanece
reservado à otimização profunda.
Reconstrução M9: duas séries limpas, cinco leitores idênticos
(8acef48a8eb7225052a48cc6eec4f4036eab3c449583c497bc220aa9cfce2fbb).
A auditoria dos recortes passou nos cinco leitores; 910 comparações
com o host portátil e 41 testes focados passaram.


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

Reconstrução M9: duas séries e cinco leitores idênticos, SHA-256
0352057be51e8db865da59c0e4fc361a76f2d9f32889c47d76c3ef228a0b129c.
910 comparações com leitor anterior, 910 com host portátil, 640
mutações CIR e 41 testes focados passaram.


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

Reconstrução M9: duas séries limpas, cinco leitores idênticos
(bef92e43fa3a4282c7063bedff9595554de5a356cc882facc796d11375c87531).
910 comparações com leitor anterior, 910 com host portátil, 41 testes
focados e auditoria dos recortes nos cinco leitores passaram.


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

Reconstrução M9: duas séries limpas, cinco leitores idênticos
(8f0231459ccdee0c264800284287171dbbf8ac67d123209ee5bd6e2412a77eca).
910 comparações com leitor anterior, 910 com host portátil, 41 testes
focados e auditoria dos recortes nos cinco leitores passaram.
Os 12 workflows de aa691fe passaram antes desta mudança.

## 2026-12-27 — M10-B, serialização de agregados escalares

Base 5350a98. Ações 671, 679, 687, 695, 703, 711 e 719 transferem
planos de assinatura, vínculos, intervalos, programas de emissão e
colisões de nomes dos parâmetros. A fixture escalar independente e
oráculos de fronteira cobrem listas vazias, múltiplas, tipos, limites,
colisão value/param, visibilidade e avanço inválido.
A reconstrução com o ZIP M9 fixado passou em duas execuções limpas;
cinco leitores ELF idênticos (sha256
2717f101a650493c9164d70665be805e2a3b9a3bdf5c6d5a62f479c4a4ae2cad).
1.003 comparações do corpus com o leitor anterior e 640 mutações de
CIR inválido passaram; audit_buffers.py aprovou os cinco leitores.
As três importações layout_* permanecem, sem símbolos indefinidos no
ELF completamente ligado. O M10 permanece aberto; a próxima etapa é
emissão AMD64 e coordenação residual de validação/serialização.

## 2026-12-27 — M10-B, emissão escalar AMD64

Base fc8aa30. Ações 727–783 transferem 45 formatos/registradores,
11 exportações, deslocamentos de pilha, transporte de argumentos e
programas de operações, terminadores e epílogos. Os 12 workflows
da base passaram. A reconstrução M9 fixa passou duas vezes, com
cinco ELF idênticos (sha256
b45512a40d37d2dbb3995e7375a74d04cf1709ebe13ff8904ab32c881cc17753).
1.003 comparações com o leitor anterior, 1.003 com o host portátil,
640 mutações de CIR inválido, testes de planos, execução AMD64 com
nove argumentos, dois testes Flow e auditoria de buffers passaram.
As três importações layout_* permanecem no objeto de entrada; não
há símbolos indefinidos no ELF completamente ligado. O M10 permanece
aberto. Próxima etapa: validadores CIR e coordenação freestanding
M4/M9 residual. A otimização profunda continua no M10.1.

## 2026-12-27 — M10-B, validador CIR escalar

Base 2f752c3. Ações 791–855 transferem 32 textos de validação,
programas de operações e terminadores, marcação de assinaturas,
intervalos de identidade, tipos, portas, roteamento e opcodes.
Duas reconstruções M9 limpas reproduziram cinco ELF idênticos
(sha256 26ba8ba020317138ecd09dcabb7173fb22d927722d8c7695aae88ec1a915e29e).
1.003 comparações com o leitor anterior, 1.003 com host portátil,
640 mutações CIR, 32 rejeições com hashes recalculados e dois
controles positivos passaram. Teste direto de planos, prova AMD64
de nove argumentos e auditoria de buffers passaram. A base teve 11
workflows aprovados e um cancelado (bootstrap). As três importações
layout_* permanecem; o ELF ligado não tem símbolos indefinidos.
Próxima etapa: coordenação freestanding M4/M9. M10 segue aberto;
M10.1 mantém a otimização profunda.

## 2026-12-27 — M10-B, coordenação freestanding M4/M9

Base d46be76. Ações 863–903 migram o programa de reconstrução,
cabeçalho M4, rota de operações de memória, alinhamento e máscara
de padding de registros e verificação de deslocamentos AMD64.
Duas reconstruções limpas com pacote M9 verificado: cinco leitores
idênticos (sha256 e018569e12529a8df99bd8e9a21896a67bcd1a0e5fe9cb661c59d3bcd32ddacf).
1.121 comparações com leitor anterior, 1.121 com host portátil,
640 mutações e 32 rejeições semânticas re-assinadas (mais dois
controles positivos) passaram. Teste direto de seis planos,
provas reais M4/M9 (incluindo 48 bytes da projeção de oito campos),
auditoria dos oito buffers em cinco leitores e inventários passaram.
O timeout de 15 s para módulos grandes foi excedido em execução
concorrente; o reteste com limite de 120 s para entradas maiores que
64 KiB concluiu com sucesso, sem aceitar timeout como rejeição.
O leitor cresce de 458.328 para 470.616 bytes; desempenho não medido.
As três importações layout_* permanecem; o ELF ligado não tem
símbolos indefinidos. M10 aberto; próxima etapa: extração, resolução
e materialização residuais, otimização profunda no M10.1.

## 2026-12-27 — M10-B, composição real e gate de autonomia

Base 0ff7f98. Ação 911 e extensão 519 admitem soma u64 entre
escalares resolvidos no recorte de buffers; nono auxiliar cell_add
lê, soma e grava sete contadores reais. Desenvolvimento e leitor
nativo produzem CIR e assembly idênticos. Dois builds M9 limpos,
cinco ELF idênticos (sha256
741d409db6b5eb5b841ad332dd2634fec7901f7a17ab6878a35b27cf68ef9a3d).
1.121 comparações com leitor anterior, 640 mutações, 32 rejeições
semânticas re-assinadas (e dois controles positivos), auditoria
de nove buffers em cinco leitores, testes diretos, cinco testes
de buffer hosted, provas nativas de valores, traps e capacidade
passaram. cell_add foi excluído somente da comparação com o leitor
anterior, que rejeita o novo caso; o caso novo tem oráculo independente.

Gate de composição: dois casos válidos hosted (borrowed_cfg e
two_borrows) bloqueiam o backend de desenvolvimento e o nativo
em todos os cinco modos. É necessária a expansão do lowering de
memória para CFG e referências múltiplas, seguida de chamadas
e loops limitados, não apenas mais dispatch escalar. Mantêm-se
os três layout_* e M10 aberto. ELF final sem símbolos indefinidos.
Medições CPU e limitações em native-composition-performance.txt.
A CI da base tinha dez workflows aprovados, bootstrap cancelado
e conformance na fila no momento da consulta; a CI da nova revisão
não foi tomada como evidência local.


## 2026-12-27 — M10-B, caminhos de referências emprestadas

Base 8c12e16. M4 aceita cadeias acíclicas ordenadas de até oito
blocos com dois parâmetros de referência u64 única ou u64.
Entrada (ref,u64) ou (ref,ref); operações load/store/add.wrapping;
jump para o bloco seguinte, retorno u64. Ação 511: formatos
91–108; opcodes e planos existentes reaproveitados. Checagens
de tipo, alias e proveniência local; ponteiros de entrada devem
ser válidos e acessíveis. Nenhuma alocação, chamada, branch ou
loop nesse recorte. cell_copy é o décimo auxiliar compilado,
utilizado no início da função no controle de linhas. C ainda
coordena a extração, os slots e os serviços; três layout_*.

Os antigos gates borrowed_cfg e two_borrows estão resolvidos;
borrowed_swap e cell_copy também passam cinco modos e testes de
execução. `python -m tools.bootstrap.audit_composition READER
--supported-only` deve passar; o gate integral ainda retorna 1
por borrowed_branch (CIR válido, ambos backends recusam).
Próximo: booleanos, desvios e junções com proveniência, chamadas,
mais parâmetros e loops limitados. Não mover C para assembly
para simular autonomia; M10 aberto, otimização profunda M10.1.

Validação: semente M9 pinada, duas reconstruções e cinco ELFs
idênticos SHA-256 48b5e457f0ffd3f7d514aac53aa5c1817e6d3edf9ecad36eef06086ff96373a3.
1.210 comparações, 640 mutações e 32 rejeições re-assinadas
(1.882), dez programas de memória em cinco leitores, quatro casos
promovidos e teste da execução dos empréstimos, cinco BufferTests e
um teste de alocação falível, test_json e test_arena aprovados.
A CI anterior tinha onze workflows aprovados e a arena falhava
no bootstrap por uma expectativa anterior à extensão 519; corrigida.
Ver bootstrap/native-borrowed-paths.txt. Nova CI ainda não validada.

Medições de CPU no mesmo módulo anterior (três amostras): C portátil
vs nativo SHA 21,16x, validate 1,256x, check-CIR 1,520x, asm-CIR
1,681x; nativo anterior vs atual 0,995x/1,018x/1,081x nas três
rotinas do leitor. Pequena amostra não prova tendência geral.

## 2026-12-27 — M10-B: DAGs de empréstimos e atualização condicional

O leitor e o backend de referência admitem até oito blocos acíclicos
alcançáveis, até três parâmetros internos, duas referências únicas u64
na entrada, bool e as comparações u64 eq/lt/le/gt/ge. Branches, jumps,
múltiplos retornos e junções preservam a distinção dos loans em cada
caminho; a ordem lexical não precisa ser topológica. O frame continua
limitado a 4096 bytes. As ações 919, 519 (planos 7–11) e 511
(formatos 109–122) introduzem partes do reconhecimento e lowering em
AILIG. C coordena o grafo, extração e materialização.
cell_replace é o 11º auxiliar genuinamente compilado; compara, grava
somente quando necessário e retorna o valor anterior, usado no controle
de descritores de função. O fallback C é exclusivo da semente.
O gate promovido testa borrowed_branch, borrowed_join, borrowed_repeat
(repetição fixa desdobrada) e cell_replace além dos casos anteriores.
O gate integral falha deliberadamente em borrowed_call: CIR 0.4 válido,
mas sem lowering de call.memory. O contrato vigente proíbe ciclos,
portanto repetição dinâmica exige evolução versionada, não só emissão.
Próximo: identidades e assinaturas por corpo, ligação e chamadas com loans,
depois iteração limitada e migração dos percursos restantes. Permanecem
layout_freestanding_source, layout_process_cir e layout_validate_tokens.
M10 aberto; benchmarks adiados por solicitação, otimização profunda M10.1.
Evidências: bootstrap/native-borrowed-dag.txt.

## 2026-12-27 — M10-B: chamadas diretas com empréstimos

Até quatro funções ordenadas, main como única exportação, duas assinaturas
de chamada (ref,u64)/(ref,ref) -> u64 e main adicional (ref,ref,u64).
Identidades canônicas de cada corpo e interface completa; ação 511
formatos 123–140. Cada função tem DAG de até oito blocos e frame <=4096
bytes. Chamadas AMD64 diretas com slots de frame distintos, ABI alinhada,
validação de loans distintos e rejeição de callgraph cíclico. Apenas
ownership borrow e retorno u64; nenhuma referência de resultado, move,
alocação, chamadas indiretas ou ciclo. O C ainda coordena o grafo,
extração, verificação e materialização; não é autonomia plena.
cell_start é o 12º auxiliar compilado, com duas chamadas internas reais
para atualizar os campos block/function no layout_add; substitui
cell_write + cell_copy nesse caminho. cell_copy permanece disponível.
Gate promove borrowed_call, borrowed_chain (quatro funções e duas
assinaturas), borrowed_load (alternativa escalar) e cell_start.
Gate integral agora falha em borrowed_return: CIR válido, ambos
backends recusam referência retornada. A leitura equivalente pode
retornar u64 em vez de exportar o loan; generalização exige análise
interprocedural de proveniência e reempréstimo. Ciclos seguem proibidos
pelo CIR 0.4; evolução versionada necessária para iteração dinâmica.
Próximo: ampliar assinaturas e retorno de referências com proveniência,
iteração limitada, depois percursos restantes. Permanecem layout_*
(layout_freestanding_source, layout_process_cir, layout_validate_tokens).
Sem benchmarks nesta etapa. M10 aberto; otimização profunda no M10.1.
Evidência: bootstrap/native-borrowed-calls.txt.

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

Bloqueios verificáveis para a migração integral: byte_span é CIR 0.4
válido (slice.index em span runtime) e ambos backends recusam. O
formato 0.4 não admite ciclos; a iteração dependente da entrada requer
contrato versionado, limites/fuel e invariantes de empréstimo.
borrowed_heap segue válido e rejeitado sem contrato de allocator e
capability. Priorizar slice/ABI de buffer dinâmico, depois ciclos
limitados com memória e heap/capability; reaproveitar essas capacidades
nos três percursos, medir imports até zero. Nenhuma importação C
removida; 15 auxiliares AILIG. Sem benchmarks, M10 aberto, M10.1 depois.

Evidência: bootstrap/native-byte-arrays.txt.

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

O seletor 258 substituiu a ordenação e o laço de proveniência por função no C nativo. O 259 projeta assinaturas e o 260 combina resolução SSA, metadados, tipos e publicação de alocações. Houve concordância nos 64 módulos diferenciais e nas 187 comparações CLI.

Os três imports C permanecem. Evidências em `bootstrap/native-module-provenance.txt`.

## 31/12/2026 — AI SDK, início experimental

Proposta `7ebd86b`; adaptador JSON Rust `1264965` com descoberta e check sem execução. Testes escritos, não executados; nenhum aceite promovido.

## 31/12/2026 — SDK-0, SDK-1 e SDK-2 experimental

Sobre `0e91dcd`, corrigimos o teste de identidade que comparava proveniências
distintas. A API Rust e o cliente Python reutilizam o validador existente.
O servidor MCP stdio expõe descoberta e check. Testes locais em Windows
x86-64 com Rust GNU LLVM e Python 3.12 verificaram paridade em três fontes,
diagnóstico, limites e conexão MCP. A regressão de composição passou após
corrigir a decodificação de links percent-encoded. A matriz normativa e o
inventário foram verificados. A CI da revisão candidata permanece necessária.
Também passaram 160 testes Rust da suíte completa e 24 testes de composição
Python. Nenhuma execução ou mutação é exposta pelo SDK. Próximo marco SDK-3.

A [CI do SDK em d8bfacd](https://github.com/RagnorEsper/AILIG/actions/runs/52978124011)
concluiu com sucesso em Ubuntu e Windows.

## 31/12/2026 — SDK-3 experimental

Sobre `35633dd`, adicionamos o worker puro e o supervisor com limites de
recursos e cancelamento. A ferramenta MCP de execução exige opt-in do operador.
Os testes locais Windows cobrem execução, autorização, quotas, timeout,
cancelamento, concorrência, limites de CPU e memória e conexão MCP. A
[CI de 703e8dc](https://github.com/RagnorEsper/AILIG/actions/runs/52979464302)
passou em Windows e Linux. O isolamento é de recursos e
processo e pressupõe um executável confiável. SDK-4 segue pendente.

## 31/12/2026 — SDK-4 experimental

Sobre `7b7e8d5`, o workspace local reutiliza patches tipados do núcleo para
consultas, propostas e validação. Commit e rollback exigem autorização do host,
revisão esperada e transação SQLite. Os testes Windows cobrem conflitos
concorrentes, escopo, adulteração, replay de rollback e MCP. A
[CI de a90bcef](https://github.com/RagnorEsper/AILIG/actions/runs/52980704716)
passou em Windows e Linux. SDK-5 é a próxima etapa.

## Integração de main e develop em 31/12/2026

A linha de trabalho passa a ser `main`. A integração preserva os 14 commits da frente SDK até `4a4510a` e os 139 commits de desenvolvimento até `824859b`. Os [25 jobs do bootstrap](https://github.com/RagnorEsper/AILIG/actions/runs/52910917666) e os outros 14 workflows do PR #68 passaram nessa revisão de desenvolvimento. A [validação do SDK](https://github.com/RagnorEsper/AILIG/actions/runs/52980704716) passou nos dois sistemas. O inventário e a referência foram regenerados após combinar as fontes. A reconstrução do leitor ainda usa o host C. O aceite do M10 e a reprodução externa permanecem pendentes.

## Separação do SDK em 31/12/2026

O [AILIG-SDK](https://github.com/RagnorEsper/AILIG-SDK) assumiu os adaptadores Rust, o cliente Python, o MCP, o workspace, os testes de integração e o [roadmap do SDK](https://github.com/RagnorEsper/AILIG-SDK/blob/main/ROADMAP.md). Os registros anteriores descrevem a fase em que os dois projetos compartilhavam repositório. O núcleo conserva a API do validador e seus testes de conformidade.
