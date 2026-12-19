# Estado em 18/12/2026

O [controle da etapa 1B](../docs/chain/README.md) passou em 100 versões acumuladas, 600 casos nos executores Python e Rust e 100 reversões. Das 100 edições, 72 apenas ampliam um limite.

A [máquina de duas instruções](../docs/modules/README.md) cobre 918 linhas, 11 módulos, migração de interface e reversão. A correção de importações está integrada aos vinculadores Python e Rust nesta revisão. O [classificador Unicode](../docs/modules/README.md) atingiu 9.554 linhas em 13 módulos com 26 casos pareados. O [projeto Unicode de 50.875 linhas](../docs/modules/README.md) cobre 22 módulos, 17 dependências transitivas e oito cenários de resolução. As três escalas de desenvolvimento foram atingidas.

O [banco em memória](../docs/bank/README.md) passou por cinco versões com consulta por chave, atualização condicional, quota e cancelamento. Foram 265 casos, quatro controles negativos de vinculação e quatro restaurações. A [compressão incremental](../docs/stream/README.md) cobre codificação e decodificação de símbolos de quatro bits, 66 testes de ida e volta e 22 fluxos inválidos. O adaptador Python mantém o estado entre chamadas. O [interpretador de atribuições](../docs/interpreter/README.md) executou 174 instruções em 13 programas. Os 49 erros preservaram as variáveis. A [máquina virtual](../docs/stackvm/README.md) executou 339 programas com saltos e pilha, limitada a oito bytes de código e 32 passos. As quatro famílias têm controles de desenvolvimento.

A [avaliação de manutenção](../docs/maintenance/README.md) validou quatro etapas cumulativas sobre 131 entradas, com duas correções na segunda etapa, quatro incompatibilidades rejeitadas e três reversões. A autoria foi compartilhada entre tarefas e respostas. Manter a avaliação independente pendente e usar novos casos reservados. A [seleção por função](../docs/context2b/README.md) economizou 19,93% na entrada local dos 100 reparos. Na etapa 2C com nomes neutros, acertou 12/12 contra 9/12 do recorte por bloco. A [localização entre módulos](../docs/context2b/README.md) acertou 6/6 defeitos isolados com fonte completa. O [ensaio de falhas combinadas](../docs/context2b/README.md) corrigiu 6/6 pares nas duas modalidades e reduziu o total registrado em 4,87% com seleção por testes de contrato. A [recuperação por testes de limite](../docs/context2b/README.md) identificou seis defeitos fora da cobertura inicial com economia de 6,20% no total registrado. O [diagnóstico combinado](../docs/context2b/README.md) evitou quatro novas tentativas em quatro cenários de cobertura parcial e economizou 3,69% frente à fonte completa. A [avaliação de cobertura](../docs/context2b/README.md) registrou 8,52% mais tokens com seleção após uma tentativa adicional. O mínimo opcional de dependências foi testado localmente. A [amostra reservada 2C](../docs/context2b/README.md) validou a proteção em 19 chamadas reais, com 6/6 acertos iniciais e 3,35% menos tokens que a fonte completa na modalidade protegida. Manter o mínimo opcional. O [ensaio de símbolos da RFC 4648](../docs/context2b/README.md) comparou quatro estratégias sem informar o número de defeitos. A indicação de cobertura integral reduziu o total observado em 3,86% frente à fonte completa. A [comparação aleatória](../docs/context2b/README.md) economizou 2,76% em tokens e levou 21,14 s adicionais. A reutilização opcional reduziu em 47,57% a preparação local em ensaio separado. O [ensaio real do cache](../docs/context2b/README.md) preservou 12/12 respostas corretas e reduziu a preparação em 47,57%, com tempo total praticamente igual. Manter o cache opcional. O [ensaio G1 e G6](../docs/diagnostics/README.md) validou as quatro correções na primeira tentativa. A orientação é opcional e preserva o compilador. A [segunda sequência cumulativa](../docs/fused/README.md) passou em 100 alterações de lógica, 100 reversões recompiladas e 1.592 casos por implementação. As [migrações de interface](../docs/fused/README.md) cobrem 11 alterações, 20 combinações incompatíveis e 11 reversões, com 926 casos por implementação. A próxima etapa é avaliar a decisão de pedir esclarecimentos diante de especificações incompletas. A reprodução independente por terceiros é requisito final obrigatório e permanece pendente. O desenvolvimento pode continuar conforme a seção 6 do roadmap.

A [etapa 1A](../docs/benchmarks/PHASES.md) mediu quatro tarefas em processos novos no Linux. A remoção experimental de uma cópia do resultado preservou as saídas do piloto. O ensaio com seis chamadas por processo preservou as 72 saídas e reduziu o tempo mediano por chamada nas 12 combinações. O [ensaio nativo](../docs/benchmarks/PHASES.md) reproduziu os 72 valores com núcleos escalares e laço C. O banco exigiu uma conversão experimental. O [ensaio com arrays](../docs/benchmarks/PHASES.md) validou 192 lotes nativos, 48 chamadas inválidas e 128 entradas adicionais de conversão. O [diagnóstico 1A](../docs/benchmarks/PHASES.md) foi concluído para o piloto Linux. Os 288 pares de tempo não mostraram vantagem repetível dos arrays. Manter a ABI experimental isolada durante a etapa 1B.

A [revisão M0–M9](../docs/AILIG_M0_M9_REVIEW.md) passou nas nove verificações do PR #11. Referência congelada em `315ee5f8419def6955243b60da9113c21cc3437d`. O [piloto Linux](../docs/benchmarks/README.md) validou 288 resultados e 100 alterações reversíveis. O banco em memória foi o caso de maior custo observado na AILIG. O [plano pós-M9](ROADMAP.md) prioriza o diagnóstico do banco por etapa e a preparação de projetos maiores com manutenção acumulada.

O [ensaio com 30 desafios inéditos](../docs/novel/README.md) registrou 28 acertos iniciais, incluindo três abstenções corretas. Os dois programas corrigidos passaram nos dois executores. Os controles gerados chegaram a 8.194 operações. As contagens locais de tokens são separadas da telemetria do provedor, que permanece indisponível neste ensaio.

O [aceite técnico do M9](../docs/AILIG_M9_ACCEPTANCE.json) cobre os pacotes a50f52f nos dois alvos x86-64. Publicação bloqueada por assinatura e revisão de redistribuição.

## Histórico até o aceite técnico

O [M4](../docs/AILIG_M4_ACCEPTANCE.json) chegou à `main` em `930bc47`.
A correção integrada pelo [PR #4](https://github.com/RagnorEsper/AILIG/pull/4) em `0dbd54f` preserva a distinção de operandos, valida arrays,
classifica orçamentos e restringe a emissão escalar à ABI e aos efeitos suportados.
O [PR #3](https://github.com/RagnorEsper/AILIG/pull/3) integrou a primeira etapa do M5 em `dfa061b`.
Consulte a [matriz normativa](../ailig/evidence/normative_matrix_0_1.json)
e a [retomada](RECOVERY_PROMPT.md). O avanço de um subconjunto requer
evidência própria e mantém os critérios de lançamento independentes.

A implementação integrada compõe CAS, aritmética, desvios e junções com referências
únicas na pilha. Execute também `sh docs/fixtures/check_ailig_m5_atomic_u64.sh`.
O [modelo SeqCst](../ailig/adr/0025-shared-sc-oracle.md) verifica duas tarefas na ABI especializada.
O [ADR 0026](../ailig/adr/0026-shared-tasks-and-device-traces.md) cobre tarefas estruturadas e simulação de RAM volátil e MMIO.
O [ADR 0027](../ailig/adr/0027-dma-handoff.md) cobre posse e coerência em DMA simulado.
O simulador DMA já entrega interrupções com latência e máscara. Até oito filas simuladas compartilham relógio e arbitragem por prioridade. O modelo TSO cobre ordens mistas na ABI x86-64. A especialização atômica do CIR cobre chamadas diretas e saltos. Desvios estáticos e junções preservam a identidade das células. O explorador TSO avalia desvios dependentes de observações atômicas. O backend x86-64 emite desvios aninhados e sucessivos. Comparações u64.eq e u64.lt aceitam duas observações independentes. Funções internas podem selecionar referências u64 emprestadas em execução, inclusive após junções. A análise rejeita origens potencialmente sobrepostas.

A [MMU simulada](../ailig/adr/0038-mmu-simulation.md) cobre um espaço de endereçamento e transições entre usuário e supervisor. A [extensão de plataforma](../ailig/adr/0039-platform.md) acrescenta dois contextos isolados e emissão ELF64. O [aceite do M5](../docs/AILIG_M5_ACCEPTANCE.json) está vinculado à implementação do PR #5 em `77e3030`. A execução privilegiada em hardware físico permanece sem validação.

[M6 concluído](../docs/AILIG_M6_ACCEPTANCE.json) no ambiente de laboratório na branch `m6-freestanding` baseada em `5119b44`. O [contrato da imagem](../ailig/spec/AILIG_M6_IMAGE_0_1.md) define o carregador Linux externo, a caixa simulada e INT3.

[M7 aceito no escopo Flow 0.5](../docs/AILIG_M7_ACCEPTANCE.json) no PR #7 sobre o PR #6. O [fluxo hosted](../ailig/spec/AILIG_M7_HOSTED_FLOW_0_4.md) compõe kernels e registra reservas persistentes. A ABI hosted mantém os critérios próprios.

Flow 0.5 oferece fonte textual e biblioteca limitada nos quatro perfis. Consulte o [contrato](../ailig/spec/AILIG_M7_FLOW_SOURCE_0_5.md). Há interpretadores Python e Rust.

O PR #7 inclui [processos e TCP](../ailig/spec/AILIG_M7_RESOURCES_0_5.md) no Flow 0.5 experimental. O [host Rust](../ailig/spec/AILIG_M7_NATIVE_HOST_0_5.md) despacha os cinco efeitos e verifica os recibos offline. A CLI nativa autoriza relógio e leitura.

O [host protegido](../ailig/spec/AILIG_M7_PROTECTED_HOST_0_5.md) verifica assinaturas independentes e admite tarefas assíncronas. Linux e Windows validados para esse escopo. M8 é o próximo marco.

A revisão de M0–M7 no PR #7 inclui regressões para os contratos de JSON, fonte,
emissão, imagem e vínculos hosted. O [ADR 0047](../ailig/adr/0047-local-edit-structure.md)
define o limite das edições de operação na preparação do M8.

## M8 · Transações de fluxo

A [API experimental](../docs/AILIG_M8_CFG.md) altera terminadores em vários
módulos puros. A coordenação é Python. A CI compara os snapshots com Rust.
Continuam pendentes interfaces entre módulos, renomeação e avaliação de reparos.

M8 · O [reparo por exemplos](../docs/AILIG_M8_CFG.md) verifica todos os módulos em Python, registra tentativas e permite repetir a avaliação.

M8 · A [ligação direta](../docs/AILIG_M8_CFG.md) verifica consumidores e provedores antes e depois da edição. Continuam pendentes dependências transitivas e renomeação.

M8 parcial — O editor Python aceita renomeações privadas simultâneas com rastreio de operações por revisão.

M8 parcial — Replay e reversão em memória de até 16 renomeações em lote disponíveis em Python.

M8 — O comando rename do ailig-graph produz snapshots e recibos comparados com Python.

M8 — Replay e reversão de históricos em Rust com testes diferenciais contra Python.

M8 — Ligação transitiva em memória com intermediários fixos, revalidação após edição e teste de execução em quatro módulos.

M8 — Ligação direta e transitiva em Rust validada contra Python antes e depois de edições.

M8 — Comandos Rust apply_cfg e apply_linked com validação de escopo, revisão e recibos comparados com Python.

M8 — Seleção, abstenção e verificação de reparos por exemplos em Python e Rust para módulos independentes.

M8 — Reparo vinculado em Python e Rust com exemplos obrigatórios do consumidor e das folhas e verificação do relatório.

M8 — Transferência de grupos privados entre módulos e verificação de recibos em Python e Rust.

M8 — Edição e verificação de exportações em Python e Rust para módulos independentes. Integração com consumidores diretos e transitivos implementada.

M8 — Avaliação de cinco tarefas com candidatos fixos, controles de regressão e evidência reproduzível. Medição com modelos e tokenizadores ainda pendente.

M8 — Classificador local com BPE avaliado em 18 instruções. Verificação reproduzida no pacote Linux x86-64. Avaliação com LLM pendente.

M8 parcial — Projeção auditável no repositório com verificação de origem, efeitos diretos e destinos. Comparação completa adiada para depois do M9 e da revisão M0–M9.

M8 — Projeção nativa, verificação de recibos e comparação com Python no pacote Linux x86-64 validadas em instalação temporária.

M8 — Diagnósticos estruturados e verificação por recompilação em Python e Rust. Corrigida a classificação de variáveis desconhecidas em return no Rust.

M8 — Sete verificações de reparos no pacote, quatro edições aceitas e três abstenções. Instalação Linux x86-64 validada.

M8 aceito no escopo experimental de grafos puros Linux x86-64 em ab5b67cfbce9b30963f14d5f9b560dd73a8c2def. Evidências em docs/AILIG_M8_ACCEPTANCE.json. M9 em andamento. A promoção normativa e a distribuição pública continuam bloqueadas.

M9 parcial. O [ciclo instalado](../docs/AILIG_M9_INDEPENDENCE.md) passou em Linux x86_64 GNU com binários de depuração.

M9 — Auditoria de ZIP com duas execuções reproduzida localmente em Linux sem ferramentas no PATH. Acompanhar o job audit por alvo.

M9 — Ciclo sem checkout aprovado duas vezes em cada alvo na revisão 54b924ad. ZIPs e relatórios conferidos em docs/m9. Windows GNU sem validação.

M9 — Inspeção de pacotes aprovada em b0f07edd. Medições Linux locais em docs/m9/linux-resources.json. Confirmar linux-runtime na CI.

M9 — Linux offline e conformidade numérica aprovados em eaddd086. Perfil 0.2 mede programas de até 194 blocos. Evidências em docs/m9.

M9 — Pacote Linux recompilado passou em 181 transações inteiras, conformidade numérica e smoke. Diagnósticos de i128 e u128 corrigidos.

M9 — Os pacotes de 4dba848 passaram nos jobs de construção Linux GNU e Windows MSVC. A suíte instalada passa a incluir 70 transações adicionais.

M9 — Conferidos os relatórios de 110ac66 nos dois alvos. Suíte de memória e modelos SC e x86-TSO integrados à conformidade instalada.

M9 — Conferidos os relatórios de memória de f52bdcdc em Linux e Windows. Implementados efeitos e prova de ABI escalar Linux.

M9 — A revisão 225c6ed passou em 31 verificações de efeitos nos dois alvos. Linux inclui prova de agregados com a rotina de referência M3.

M9 — O emissor ELF Linux admite projeções de registros planos para registros e opções. Os três exemplos passaram em 12 chamadas no pacote local.

M9 — Registros aninhados, projeção direta e opção de registro validados no ELF Linux. Os sete exemplos instalados cobrem 28 chamadas.

M9 — Emissão x86-64 de chamadas diretas locais em cadeia entre funções de registro. A revisão anterior 59e2f9e passou nas dez verificações remotas.

M9 — Conferência conjunta dos 11 artefatos de a7c0a00 concluída localmente. Primeiro relatório em docs/m9/candidate-a7c0a00.json. Distribuição sem assinatura.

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
