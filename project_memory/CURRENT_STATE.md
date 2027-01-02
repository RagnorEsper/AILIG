# Estado em 31/12/2026

O bootstrap com host C passou no PR #71. O leitor de CIR passou a consultar os tipos de retorno em lote. A validação do lote é independente do aceite do PR #71.

A linha de desenvolvimento é `main`. O [PR #68](https://github.com/RagnorEsper/AILIG/pull/68) reúne os PRs #45 a #67. Consulte os resultados do CI associados ao SHA em análise. O [registro de integração](INTEGRATION_2026-12-30.md) descreve a base anterior.

Na extração nativa, o plano 134 consome os eventos de cabeçalho do módulo. O plano 134 também calcula os intervalos das funções, aloca os blocos e conta operações. Na leitura CIR, o plano dimensiona a arena inteira e grava nomes, aridades e indicadores. O adaptador ainda encaminha parâmetros, operandos e terminadores aos decodificadores.

O plano 244 verifica o limite de 1 MiB e rejeita NUL antes de reservar a cópia. O plano 244 entrega o comprimento e a contagem de linhas ao adaptador do plano 99 sem uma segunda contagem.

O plano 192 cria a região de trabalho nativa. O plano 219 libera o mesmo descritor sem reconstruí-lo a partir do ponteiro.

O plano 219 coordena a liberação dos quatro recursos temporários de freestanding_process. As três entradas do host permanecem necessárias.

O plano 192 mantém o programa restante e a fase numa região de duas palavras. O host ainda executa as operações e gerencia os buffers.

A [auditoria de alcance](../tools/bootstrap/audit_host_closure.sh) identificou 151 funções C compartilhadas pelas três entradas com GCC 14.2. O total inclui referências por ponteiro e depende do compilador. O teste de ligação sem C continua em `audit_host.sh`.

## M10 em desenvolvimento

M10-A concluído no Linux x86-64. M10-B em andamento, com partes de M10-C e M10-D já migradas. No [leitor nativo](../bootstrap/README.md), os planos 259, 261 e 258 cobrem assinaturas, semântica e proveniência. O [plano 261](../bootstrap/native-module-semantics.txt) cabe nas oito regiões V5.

| Importação do host C | Trabalho restante |
| --- | --- |
| `layout_freestanding_source` | Finalizar a extração e conversão de fontes freestanding |
| `layout_validate_tokens` | Concluir a validação do fluxo de tokens |
| `layout_process_cir` | Concluir a leitura, validação e emissão a partir de CIR |

Os [planos 262 e 263](../bootstrap/native-module-semantics.txt) resolvem os tipos dos parâmetros por bloco e a sequência de emissão até o fechamento de cada função em fonte e CIR. A próxima etapa é migrar a aplicação dos eventos de extração e a coordenação da saída canônica. O aceite depende de reconstruções completas, auditoria da ligação e reprodução externa. Ver [retomada](RECOVERY_PROMPT.md) e [prioridades](ROADMAP.md).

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

## Diagnóstico arquitetural (2027-01-01)

As três dependências C restantes (`layout_freestanding_source`, `layout_validate_tokens`, `layout_process_cir`) persistem porque o host ainda controla:

1. O loop principal de efeitos (`freestanding_process`).
2. A aplicação dos eventos de linha em `borrowed_extract` (SRC_FN, SRC_BLOCK, SRC_LET, terminadores).
3. A coordenação final de codificação e selagem em `borrowed_encode` + `output_finish`.

A estratégia de planos individuais (196/197, 262, 263, etc.) reduziu decisões pontuais, mas o C continua como orquestrador de estado e recursos. Isso cria risco de migração incremental indefinida sem eliminar a dependência estrutural.

**Próximo incremento concreto:** Plano 264 — aplicação nativa de eventos de extração (migrar o corpo de `borrowed_extract` para AILIG, mantendo o adaptador C apenas para materialização de regiões e verificação de limites).

Auditoria atual (audit_host_closure.sh):
- layout_validate_tokens: 314
- layout_process_cir: 257
- layout_freestanding_source: 152
- shared: 151
