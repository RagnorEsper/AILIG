# Retomada

Leia [identidade](PROJECT_IDENTITY.md), [estado](CURRENT_STATE.md),
[histórico](PHASE_HISTORY.md), [decisões](ARCHITECTURAL_DECISIONS.md) e
[roadmap](ROADMAP.md). Confira `git status`, `git rev-parse HEAD`, a base e
os PRs abertos. Registre o SHA a que cada resultado pertence.

Na raiz, com as dependências de desenvolvimento instaladas, execute

```sh
cargo build --locked --manifest-path ailig/validator-rs/Cargo.toml --bins
python -m unittest ailig.tests.test_composition_0_4
python -m ailig.normative_matrix_0_1 --check
python -m ailig.language_inventory_0_1 --check
python -m unittest discover -s docs/fixtures -p 'test_ailig_m4_scalar.py'
```

Use Linux x86-64 com GNU binutils para a suíte ELF. Atualize o histórico e
os vínculos quando mudar a fase. Regenere as evidências afetadas antes do
commit e confira a CI do próprio candidato.

Para a etapa de compartilhamento, execute `python -m unittest ailig.tests.test_shared_memory_0_4 docs.fixtures.test_ailig_m5_shared` no Linux x86-64.

Execute também `python -m unittest ailig.tests.test_device_memory_0_4` e valide o pacote instalado.

Valide DMA com `python -m unittest ailig.tests.test_dma_memory_0_4`.

Confira o recibo de interrupções com `ailig simulate-dma-irq-0.1 ailig/examples/m5_dma_irq.json`.

Valide também `ailig simulate-dma-queues-0.1 ailig/examples/m5_dma_queues.json`. M10 e M11 estão planejados após M9.

Execute `python -m unittest ailig.tests.test_shared_memory_0_4 docs.fixtures.test_ailig_m5_shared` para verificar a ordenação x86-64.

Consulte a [ADR 0031](../ailig/adr/0031-shared-cir.md) e execute os testes de composição antes de ampliar o controle de fluxo compartilhado.

Confira as [regras estáticas](../ailig/adr/0032-shared-branches.md) e a [exploração dinâmica](../ailig/adr/0033-dynamic-shared.md) junto à [emissão aninhada](../ailig/adr/0034-nested-shared.md).

Valide as [comparações de observações](../ailig/adr/0035-paired-observations.md) com os testes de composição e as fixtures nativas.

Verifique a [seleção dinâmica de referências](../ailig/adr/0037-selected-borrows.md) nos testes de composição e emissão escalar.

Valide o [modelo de MMU](../ailig/adr/0038-mmu-simulation.md) com `python -m unittest ailig.tests.test_device_memory_0_4` e a plataforma com `python -m unittest docs.fixtures.test_ailig_m5_shared.PlatformTests`.

Confira a base do PR #5 e valide o M6 com `python -m unittest docs.fixtures.test_ailig_m4_scalar.FreestandingTests` e `native-smoke` no pacote Linux instalado.

Confira o [aceite M6](../docs/AILIG_M6_ACCEPTANCE.json) e a ordem de integração dos PRs #5 e #6 antes da integração do PR #7.

No M7 execute `python -m unittest ailig.tests.test_hosted_flow_0_4` após compilar os binários Rust e confira a ordem de integração dos PRs dependentes.

Valide também `python -m unittest ailig.tests.test_g_flow_0_5` e os exemplos .flow no pacote Linux.

Execute `python -m unittest ailig.tests.test_hosted_resources_0_5` e confira a evidência dos provedores no pacote Linux.

Compile Rust e execute `python -m unittest ailig.tests.test_flow_rust_0_5` e os testes dos provedores. Consulte o [contrato verificado](../ailig/spec/AILIG_M7_VERIFIED_FLOW_0_5.md).

Para o host nativo rode `cargo test --locked --manifest-path ailig/validator-rs/Cargo.toml --test flow_host_0_5` e confira o teste do pacote instalado.

Ao modificar o host, revalidar aprovação, auditoria e recuperação em Linux e Windows.
Revisar M8 após conferir o [aceite M7](../docs/AILIG_M7_ACCEPTANCE.json). Não confundir replay simples com conclusão assinada.

Após compilar os binários Rust, rode `python -m unittest ailig.tests.test_review_contracts_0_4`.
Em Linux x86-64, execute também `python -m unittest discover -s docs/fixtures -p 'test_ailig*.py'`.
No M8, preserve o [escopo da edição local](../ailig/adr/0047-local-edit-structure.md) ao criar operações de grafo.

Para verificar o M8, leia o [contrato](../docs/AILIG_M8_CFG.md) e execute `python -m unittest ailig.tests.test_graph_transaction_0_5` após compilar os binários Rust.

Confira a [referência 315ee5f](../docs/benchmarks/reference.json). Execute `python -m tools.review` e `python -m tools.bench.verify docs/benchmarks/pilot-linux.json tools/bench/changes.json`. Siga o [protocolo comparativo](../docs/benchmarks/README.md) para reproduzir o piloto. Preserve os dados da referência ao medir novas versões e separe uso de modelos dos controles sintéticos. Preserve o vínculo do aceite técnico com a50f52f. Não promover os ZIPs sem assinatura oficial e revisão de redistribuição.

## Roteiro histórico da validação M9

Conferir o aceite experimental de M8 e priorizar instalação limpa, matriz de suporte, dependências e proveniência. Manter a avaliação comparativa após revisão M0–M9.

Repetir [independence](../docs/AILIG_M9_INDEPENDENCE.md) em máquinas limpas com os ZIPs publicados pela CI, sem presumir isolamento completo pelo PATH.

No PR #9, verificar os jobs audit e a revisão em audit.json de cada plataforma antes de registrar o resultado.

Verificar os novos jobs inspect do PR #9. Os arquivos docs/m9 registram a revisão 54b924ad e devem permanecer vinculados aos ZIPs daquela execução.

Conferir ailig-linux-runtime, imagem, relatório offline e amostras. RSS nulo significa dado indisponível.

Para M9, consultar docs/m9/linux-offline.json e ledger-current.json. Conferir linux-runtime com a imagem fixada e o perfil 0.2.

Revalidar o inventário depois de editar o roadmap ou os workflows. Conferir registry check e pacotes do PR #9.

Verificar os artefatos ailig-installed por alvo do PR #9 e distinguir os totais de inteiros, tipos estruturados e ponto flutuante.

Conferir os relatórios ailig-installed do PR #9. Esperados 45 casos de memória em ambos os alvos e 16 casos adicionais de modelo concorrente no Linux.

No PR #9, conferir report.effects nos dois alvos e abi.calls no artefato ailig-installed do Linux.

Verificar abi.aggregate_fixture no artefato ailig-installed do Linux. A prova em assembly não habilita geração geral de agregados no backend.

Conferir abi.compiled_records no relatório instalado Linux do PR #9. Distinguir as 12 chamadas geradas das 33 chamadas de referência.

No PR #9, confirmar os sete itens de abi.compiled_records em Linux e verificar a CI de conformidade geral.

Conferir calls e chain entre os nove itens de abi.compiled_records no Linux e verificar a CI do PR #9.

Conferir o job candidate e o artefato ailig-package-candidate no PR #9. verified-unsigned mantém a promoção bloqueada.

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

Para conferir o [ensaio de desafios inéditos](../docs/novel/README.md), preserve o histórico e as primeiras respostas. Reproduza os módulos tools.novel.tokens, tools.novel.evaluate e tools.novel.stress com --check. O conjunto está público e deve ser separado de futuros testes cegos.

Retomar pelas entregas 1A e 1B do [plano pós-M9](ROADMAP.md). Primeiro separar os custos do banco em memória. Preservar o piloto congelado e registrar medições de candidatos separadamente.

## Retomada da etapa 1A

A [etapa 1A](../docs/benchmarks/PHASES.md) mediu quatro tarefas em processos novos no Linux. A remoção experimental de uma cópia do resultado preservou as saídas do piloto. O ensaio com seis chamadas por processo preservou as 72 saídas e reduziu o tempo mediano por chamada nas 12 combinações. O [ensaio nativo](../docs/benchmarks/PHASES.md) reproduziu os 72 valores com núcleos escalares e laço C. O banco exigiu uma conversão experimental. O [ensaio com arrays](../docs/benchmarks/PHASES.md) validou 192 lotes nativos, 48 chamadas inválidas e 128 entradas adicionais de conversão. O [diagnóstico 1A](../docs/benchmarks/PHASES.md) foi concluído para o piloto Linux. Os 288 pares de tempo não mostraram vantagem repetível dos arrays. Manter a ABI experimental isolada durante a etapa 1B. Repita em outra máquina antes de integrar a variante. Preserve a árvore congelada.

## 18/12/2026 · Manutenção acumulada

O [controle da etapa 1B](../docs/chain/README.md) passou em 100 versões acumuladas, 600 casos nos executores Python e Rust e 100 reversões. Das 100 edições, 72 apenas ampliam um limite.

A [máquina de duas instruções](../docs/modules/README.md) cobre 918 linhas, 11 módulos, migração de interface e reversão. A correção de importações está integrada aos vinculadores Python e Rust nesta revisão. O [classificador Unicode](../docs/modules/README.md) atingiu 9.554 linhas em 13 módulos com 26 casos pareados. O [projeto Unicode de 50.875 linhas](../docs/modules/README.md) cobre 22 módulos, 17 dependências transitivas e oito cenários de resolução. As três escalas de desenvolvimento foram atingidas.

O [banco em memória](../docs/bank/README.md) passou por cinco versões com consulta por chave, atualização condicional, quota e cancelamento. Foram 265 casos, quatro controles negativos de vinculação e quatro restaurações. A [compressão incremental](../docs/stream/README.md) cobre codificação e decodificação de símbolos de quatro bits, 66 testes de ida e volta e 22 fluxos inválidos. O adaptador Python mantém o estado entre chamadas. O [interpretador de atribuições](../docs/interpreter/README.md) executou 174 instruções em 13 programas. Os 49 erros preservaram as variáveis. A [máquina virtual](../docs/stackvm/README.md) executou 339 programas com saltos e pilha, limitada a oito bytes de código e 32 passos. As quatro famílias têm controles de desenvolvimento.

A [avaliação de manutenção](../docs/maintenance/README.md) validou quatro etapas cumulativas sobre 131 entradas, com duas correções na segunda etapa, quatro incompatibilidades rejeitadas e três reversões. A autoria foi compartilhada entre tarefas e respostas. Manter a avaliação independente pendente e usar novos casos reservados. A [seleção por função](../docs/context2b/README.md) economizou 19,93% na entrada local dos 100 reparos. Na etapa 2C com nomes neutros, acertou 12/12 contra 9/12 do recorte por bloco. A [localização entre módulos](../docs/context2b/README.md) acertou 6/6 defeitos isolados com fonte completa. O [ensaio de falhas combinadas](../docs/context2b/README.md) corrigiu 6/6 pares nas duas modalidades e reduziu o total registrado em 4,87% com seleção por testes de contrato. A [recuperação por testes de limite](../docs/context2b/README.md) identificou seis defeitos fora da cobertura inicial com economia de 6,20% no total registrado. O [diagnóstico combinado](../docs/context2b/README.md) evitou quatro novas tentativas em quatro cenários de cobertura parcial e economizou 3,69% frente à fonte completa. A [avaliação de cobertura](../docs/context2b/README.md) registrou 8,52% mais tokens com seleção após uma tentativa adicional. O mínimo opcional de dependências foi testado localmente. A [amostra reservada 2C](../docs/context2b/README.md) validou a proteção em 19 chamadas reais, com 6/6 acertos iniciais e 3,35% menos tokens que a fonte completa na modalidade protegida. Manter o mínimo opcional. O [ensaio de símbolos da RFC 4648](../docs/context2b/README.md) comparou quatro estratégias sem informar o número de defeitos. A indicação de cobertura integral reduziu o total observado em 3,86% frente à fonte completa. A [comparação aleatória](../docs/context2b/README.md) economizou 2,76% em tokens e levou 21,14 s adicionais. A reutilização opcional reduziu em 47,57% a preparação local em ensaio separado. O [ensaio real do cache](../docs/context2b/README.md) preservou 12/12 respostas corretas e reduziu a preparação em 47,57%, com tempo total praticamente igual. Manter o cache opcional. O [ensaio G1 e G6](../docs/diagnostics/README.md) validou as quatro correções na primeira tentativa. A orientação é opcional e preserva o compilador. A [segunda sequência cumulativa](../docs/fused/README.md) passou em 100 alterações de lógica, 100 reversões recompiladas e 1.592 casos por implementação. As [migrações de interface](../docs/fused/README.md) cobrem 11 alterações, 20 combinações incompatíveis e 11 reversões, com 926 casos por implementação. A próxima etapa é avaliar a decisão de pedir esclarecimentos diante de especificações incompletas. A reprodução independente por terceiros é requisito final obrigatório e permanece pendente. O desenvolvimento pode continuar conforme a seção 6 do roadmap.
