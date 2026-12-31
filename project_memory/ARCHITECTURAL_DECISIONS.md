# Decisões

O [diretório de ADRs](../ailig/adr) é a referência. Para esta etapa, leia o
[ADR 0022 sobre memória](../ailig/adr/0022-typed-memory-cir-and-source.md) e o
[ADR 0023 sobre origens e admissão](../ailig/adr/0023-value-origin-and-scalar-admission.md).

Para o M5, consulte o [ADR 0024](../ailig/adr/0024-atomic-stack-flow.md).

O [ADR 0025](../ailig/adr/0025-shared-sc-oracle.md) delimita o modelo de compartilhamento SeqCst.

[ADR 0026](../ailig/adr/0026-shared-tasks-and-device-traces.md) · Tarefas e dispositivos simulados.

[ADR 0027](../ailig/adr/0027-dma-handoff.md) · Transferência de posse e coerência simulada de DMA.

A [ADR 0028](../ailig/adr/0028-dma-irq.md) define o relógio virtual e o atendimento por época antes da retomada do buffer.

A [ADR 0029](../ailig/adr/0029-dma-queues.md) define a arbitragem determinística sem preempção. A recompilação autônoma e as ferramentas próprias têm critérios separados após M9.

A [ADR 0030](../ailig/adr/0030-shared-x86-tso.md) separa o modelo TSO específico de x86-64 do contrato SeqCst.

A [ADR 0031](../ailig/adr/0031-shared-cir.md) especifica a substituição de parâmetros por células atômicas antes da execução.

A [ADR 0032](../ailig/adr/0032-shared-branches.md) limita os desvios a condições conhecidas antes da execução e verifica a origem das referências por contexto de chamada.

A [ADR 0033](../ailig/adr/0033-dynamic-shared.md) separa a exploração de caminhos dinâmicos da geração de sequências estáticas.

A [ADR 0034](../ailig/adr/0034-nested-shared.md) define a verificação de prefixos comuns e a preservação de observações na pilha.

A [ADR 0035](../ailig/adr/0035-paired-observations.md) conserva as observações de cada tarefa até o último uso em comparações.

A [ADR 0037](../ailig/adr/0037-selected-borrows.md) amplia a [ADR 0036](../ailig/adr/0036-borrowed-returns.md) com seleção dinâmica e análise conservadora das origens possíveis em cada retorno.

A [ADR 0038](../ailig/adr/0038-mmu-simulation.md) define a máquina virtual privada e a política de invalidação explícita após cada mudança de mapeamento.

O [ADR 0039](../ailig/adr/0039-platform.md) separa o catálogo de intrínsecos, as concessões externas e a simulação de contextos.

O [ADR 0040](../ailig/adr/0040-freestanding-image.md) separa a entrada freestanding do carregador de teste.

O [ADR 0041](../ailig/adr/0041-hosted-flow.md) separa a reserva por importação da autorização de cada provedor.

O [ADR 0042](../ailig/adr/0042-flow-source.md) preserva o formato 0.4 e introduz a biblioteca por perfil no formato 0.5.

O [ADR 0043](../ailig/adr/0043-hosted-resources.md) mantém os comandos e destinos TCP sob autoridade do host.

O [ADR 0044](../ailig/adr/0044-independent-flow.md) exige concordância entre compiladores no adaptador verificado e mantém um único despacho.

O [ADR 0045](../ailig/adr/0045-native-flow-host.md) separa concessões do host, despacho e recuperação nativa.

O [ADR 0046](../ailig/adr/0046-signed-flow.md) separa chaves de operador e runtime no host protegido.

A [ABI hosted](../ailig/spec/HOSTED_CAPABILITY_ABI_0_5.md) congela a fronteira lógica do Flow 0.5. Os provedores permanecem experimentais e o núcleo compartilhado mantém 141 operações.

O [ADR 0047](../ailig/adr/0047-local-edit-structure.md) separa alterações locais de expressão e futuras transações de grafo.

O escopo de edição de terminadores é externo à proposta e separado do escopo de operações. Cada transação vincula todo o conjunto de módulos.

Decisão — Separar a conformidade contínua da comparação de desempenho. A versão 1.0 depende da revisão geral, avaliação, otimização e revalidação. Preservar M10 e M11 como trilha de autonomia.

A referência de comparação usa a árvore Git de `ailig/` e o commit que passou na CI. Os programas e o medidor do piloto ficam fora dessa árvore. Toda medição inclui a validação funcional. As respostas de modelos e a telemetria informada são avaliadas separadamente dos controles determinísticos.

O ensaio exploratório preserva em commits distintos o compromisso dos enunciados e as primeiras respostas. Correções posteriores têm contagem própria. Manter separadas a contagem local sobre texto canônico e a telemetria de uso informada pelo provedor.

## AI SDK — decisão experimental

Reutilizar API Rust 0.1, sem duplicar semântica. Primeiro transporte: JSON único via stdin/stdout, limite de 64 KiB, operações fechadas capabilities/check. Sem execução, mutação, caminhos fornecidos pelo agente ou rede. MCP e isolamento de recursos ficam para etapas posteriores. Decisão sujeita a validação.

SDK-2 reutiliza o adaptador Rust por meio do cliente Python e do SDK MCP
oficial em stdio. O operador seleciona o binário confiável. A validação
semântica não concede autorização de efeitos. O isolamento rígido fica no SDK-3.

SDK-3 separa o worker Rust do supervisor Python. O operador autoriza a execução
explicitamente. Windows usa Job Objects e Linux usa limites de processo.
O escopo é AILIG-G puro e executável confiável. Não há sandbox de rede ou
isolamento entre usuários.

SDK-4 usa um banco SQLite local controlado pelo operador. O agente recebe
consulta, proposta e validação. Commit e rollback exigem autoridade do host e
comparação da revisão atual. O rollback reproduz o patch e registra nova revisão.
