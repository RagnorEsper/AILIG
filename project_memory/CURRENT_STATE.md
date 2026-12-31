# Estado em 31/12/2026

A linha de desenvolvimento é `main`. O [PR #68](https://github.com/RagnorEsper/AILIG/pull/68) reúne os PRs #45 a #67. Consulte os resultados do CI associados ao SHA em análise. O [registro de integração](INTEGRATION_2026-12-30.md) descreve a base anterior.

## M10 em desenvolvimento

M10-A concluído no Linux x86-64. M10-B em andamento, com partes de M10-C e M10-D já migradas. No [leitor nativo](../bootstrap/README.md), os planos 259, 261 e 258 cobrem assinaturas, semântica e proveniência. O [plano 261](../bootstrap/native-module-semantics.txt) cabe nas oito regiões V5.

| Importação do host C | Trabalho restante |
| --- | --- |
| `layout_freestanding_source` | Finalizar a extração e conversão de fontes freestanding |
| `layout_validate_tokens` | Concluir a validação do fluxo de tokens |
| `layout_process_cir` | Concluir a leitura, validação e emissão a partir de CIR |

Os [planos 262 e 263](../bootstrap/native-module-semantics.txt) resolvem os tipos dos parâmetros por bloco e a sequência de emissão por função. A próxima etapa é migrar a aplicação dos eventos de extração e a coordenação da saída canônica. O aceite depende de reconstruções completas, auditoria da ligação e reprodução externa. Ver [retomada](RECOVERY_PROMPT.md) e [prioridades](ROADMAP.md).

## Limites das evidências

- A [revisão M0–M9](../docs/AILIG_M0_M9_REVIEW.md) em `315ee5f` é a referência
  experimental. O [aceite M9](../docs/AILIG_M9_ACCEPTANCE.json) cobre apenas
  os pacotes de `a50f52f`. A distribuição pública continua bloqueada.
- A [matriz normativa](../ailig/evidence/normative_matrix_0_1.json) mantém
  abertas as lacunas `systems-effects` e `ai-graph-patch`.
- Os [experimentos de contexto](../docs/context2b/README.md) distinguem
  contagens locais e sessões reais. Ainda falta reprodução por terceiros,
  requisito final obrigatório. O M10 está em desenvolvimento e o M11 permanece planejado.

Consulte o [histórico](PHASE_HISTORY.md) para resultados por etapa e a
[retomada](RECOVERY_PROMPT.md) para verificar uma nova revisão.

## Frente AI Integration SDK — 31/12/2026

[Plano SDK](../AILIG%20AI%20Integration%20SDK.md). SDK-0 e SDK-1 implementados no escopo experimental somente leitura. SDK-2 inclui cliente Python, API Rust e servidor MCP stdio para descoberta e validação. Consulte [contrato e reprodução](../docs/sdk/README.md). A validação local em Windows x86-64 usou Rust GNU LLVM e Python 3.12, com paridade de hashes Python/Rust e conexão MCP real. A [CI de d8bfacd](https://github.com/RagnorEsper/AILIG/actions/runs/52978124011) passou em Windows MSVC e Linux. Os gates M0–M11 e a reprodução externa permanecem inalterados.

SDK-3 está implementado experimentalmente com worker Rust puro, supervisor
Python, limites de CPU/memória/tempo/saída/operações e cancelamento. A execução
MCP é opt-in pelo operador. Testes locais Windows passaram e a
[CI de 703e8dc](https://github.com/RagnorEsper/AILIG/actions/runs/52979464302)
passou em Windows e Linux. Os limites de
isolamento e o executável confiável estão descritos no guia SDK.

SDK-4 implementado experimentalmente para grafos puros 0.3 com propostas,
validação tipada, commit e rollback locais em SQLite. A autorização de escrita
fica no host do operador. MCP expõe consultas e propostas opcionais. Testes
locais Windows passaram e a [CI de a90bcef](https://github.com/RagnorEsper/AILIG/actions/runs/52980704716)
passou em Windows e Linux.
SDK-5 segue pendente.
