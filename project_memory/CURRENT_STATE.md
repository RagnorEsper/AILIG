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

[Plano SDK](../AILIG%20AI%20Integration%20SDK.md). SDK-0 e SDK-1 implementados no escopo experimental somente leitura. SDK-2 inclui cliente Python, API Rust e servidor MCP stdio para descoberta e validação. Consulte [contrato e reprodução](../docs/sdk/README.md). A validação local em Windows x86-64 usou Rust GNU LLVM e Python 3.12, com paridade de hashes Python/Rust e conexão MCP real. A [CI de d8bfacd](https://github.com/RagnorEsper/AILIG/actions/runs/52978124011) passou em Windows MSVC e Linux. Os gates M0–M11 e a reprodução externa permanecem inalterados.

SDK-3 está implementado experimentalmente com worker Rust puro, supervisor
Python, limites de CPU/memória/tempo/saída/operações e cancelamento. A execução
MCP é opt-in pelo operador. Testes locais Windows passaram e a
[CI de 703e8dc](https://github.com/RagnorEsper/AILIG/actions/runs/52979464302)
passou em Windows e Linux. SDK-4 é a próxima frente. Os limites de
isolamento e o executável confiável estão descritos no guia SDK.

SDK-4 implementado experimentalmente para grafos puros 0.3 com propostas,
validação tipada, commit e rollback locais em SQLite. A autorização de escrita
fica no host do operador. MCP expõe consultas e propostas opcionais. Testes
locais Windows passaram e a [CI de a90bcef](https://github.com/RagnorEsper/AILIG/actions/runs/52980704716)
passou em Windows e Linux.
SDK-5 segue pendente.
