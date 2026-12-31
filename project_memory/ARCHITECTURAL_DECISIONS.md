# Decisões

## Decodificação e emissão de módulos — 2026-12-31

O plano 262 recebe os hashes em posições de 65 bytes. O adaptador só publica os tipos quando o bloco inteiro foi resolvido. O plano 263 lê a arena imutável e produz uma sequência ordenada por função. O adaptador confere os índices antes de aplicar os efeitos. Os planos 193 e 92 continuam disponíveis para consultas individuais e comparação.

## Integração em develop — 2026-12-30

O seletor 261 trabalha diretamente sobre a arena de blocos. Depois da leitura de cada par de metadados, a posição já consumida pode armazenar a ordem de alocação. Essa reutilização evita uma nona região e mantém os alvos restritos à função atual.

M10 segue aberto com três imports C. Ver [integração e CI](INTEGRATION_2026-12-30.md) e [evidência funcional](../bootstrap/native-module-semantics.txt).

O [diretório de ADRs](../ailig/adr) é a referência. Para esta etapa, leia o
[ADR 0022 sobre memória](../ailig/adr/0022-typed-memory-cir-and-source.md) e o
[ADR 0023 sobre origens e admissão](../ailig/adr/0023-value-origin-and-scalar-admission.md).

Para o M5, consulte o [ADR 0024](../ailig/adr/0024-atomic-stack-flow.md).

O [ADR 0025](../ailig/adr/0025-shared-sc-oracle.md) delimita o modelo de compartilhamento SeqCst.

## Autonomia e evidências

- Conservar a semente M9 identificada e auditar os objetos ligados, os símbolos e as ferramentas necessárias após a semente.
- Preservar a ABI V5 e os limites de regiões durante a migração. Verificar intervalos e propriedade antes de reutilizar memória.
- Manter a otimização profunda em M10.1. Os critérios de [aceite do M10](../AILIG_RESEARCH_AND_ROADMAP.md) exigem duas cadeias limpas e reprodução independente.
- Registrar decisões duradouras aqui ou em um ADR. Os resultados de cada revisão pertencem ao [histórico](PHASE_HISTORY.md).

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
