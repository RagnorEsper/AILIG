# Estado em 19/12/2026

## Desenvolvimento

A etapa 1B do [plano pós-M9](ROADMAP.md) está em andamento.
O [piloto de desempenho](../docs/benchmarks/PHASES.md) concluiu a etapa 1A em Linux.
A [manutenção cumulativa](../docs/fused/README.md) cobre 100 alterações
de lógica e suas reversões. A migração seguinte verificou 11 mudanças de
interface, 20 combinações incompatíveis e 11 reversões em Python e Rust.
O próximo estudo avalia pedidos de esclarecimento com especificações incompletas.

## Limites das evidências

- A [revisão M0–M9](../docs/AILIG_M0_M9_REVIEW.md) em `315ee5f` é a referência
  experimental. O [aceite M9](../docs/AILIG_M9_ACCEPTANCE.json) cobre apenas
  os pacotes de `a50f52f`. A distribuição pública continua bloqueada.
- A [matriz normativa](../ailig/evidence/normative_matrix_0_1.json) mantém
  abertas as lacunas `systems-effects` e `ai-graph-patch`.
- Os [experimentos de contexto](../docs/context2b/README.md) distinguem
  contagens locais e sessões reais. Ainda falta reprodução por terceiros,
  requisito final obrigatório. M10 e M11 continuam no plano de autonomia.

Consulte o [histórico](PHASE_HISTORY.md) para resultados por etapa e a
[retomada](RECOVERY_PROMPT.md) para verificar uma nova revisão.

## Frente AI Integration SDK — 31/12/2026

[Plano SDK](../AILIG%20AI%20Integration%20SDK.md). Primeiro adaptador Rust somente leitura em `ailig/validator-rs/src/bin/ailig-ai-sdk.rs`, commit `1264965`. Compilação e testes reais pendentes; SDK-0/1 não aceitos. Próximo: executar cargo test --locked --bin ailig-ai-sdk no crate e verificar paridade Python/Rust.
