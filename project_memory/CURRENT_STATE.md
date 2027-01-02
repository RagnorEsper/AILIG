# Estado em 02/01/2027

O candidato após o [PR #75](https://github.com/RagnorEsper/AILIG/pull/75) transfere o ciclo de recursos do plano 192, a comparação canônica e a ordenação de tipos e blocos para AILIG. A [auditoria](AUDITORIA_HOST_2027_01_02.md) mediu 282 funções C alcançáveis, das quais 120 são compartilhadas. Nenhum callback de regra em `.step` voltou a usar C. As três entradas externas ainda são necessárias. Duas construções hospedadas a partir do M9 fixado produziram o mesmo primeiro estágio. A ligação direta retorna 1. A prova sem C e a reprodução por terceiros continuam pendentes.

A linha de desenvolvimento é `main`. O [PR #68](https://github.com/RagnorEsper/AILIG/pull/68) reúne os PRs #45 a #67. Consulte os resultados do CI associados ao SHA em análise. O [registro de integração](INTEGRATION_2026-12-30.md) descreve a base anterior.

Na extração nativa, o plano 134 consome os eventos de cabeçalho do módulo. O plano 134 também calcula os intervalos das funções, aloca os blocos e conta operações. Na leitura CIR, o plano dimensiona a arena inteira e grava nomes, aridades e indicadores. Em fonte, o plano 264 aplica os eventos agendados pelo plano 134. O caminho CIR ainda tem controle próprio.

O plano 192 compõe a classificação de fonte, normalização, índice de linhas e restauração de delimitadores. Para CIR de memória, decide a rota diretamente nos nós e nas strings do parser. O estado tem seis palavras. O programa de efeitos vem da regra 863. O plano autoriza a emissão após igualdade exata e encerra as cinco regiões próprias. O plano 219 continua em outros contextos e nos testes de referência.

O plano 135 escreve fragmentos e campos de resumo, preserva o dono durante crescimento e libera buffers próprios. Os corpos são selados por intervalo no destino. O plano 265 ordena até dez tipos da interface freestanding e o 266 ordena as chaves de tipos escalares e blocos por intercalação estável. O plano 243 controla a publicação.

O próximo obstáculo está no despacho dos efeitos tipados. `borrowed_bind_arena` materializa ponteiros em `borrowed_path.blocks` após validar os índices. A extração, a verificação e a emissão ainda os consomem. O plano 261 utiliza sete regiões próprias da etapa semântica. A integração requer conservar deslocamentos entre fases e trocar as vistas de cada etapa.

## M10 em desenvolvimento

M10-A concluído no Linux x86-64. M10-B em andamento, com partes de M10-C e M10-D já migradas. No [leitor nativo](../bootstrap/README.md), os planos 259, 261 e 258 cobrem assinaturas, semântica e proveniência. O [plano 261](../bootstrap/native-module-semantics.txt) cabe nas oito regiões V5.

| Importação do host C | Trabalho restante |
| --- | --- |
| `layout_freestanding_source` | Finalizar a extração e conversão de fontes freestanding |
| `layout_validate_tokens` | Concluir a validação do fluxo de tokens |
| `layout_process_cir` | Concluir a leitura, validação e emissão a partir de CIR |

Os [planos 262 e 263](../bootstrap/native-module-semantics.txt) resolvem os tipos dos parâmetros por bloco e a sequência de emissão até o fechamento de cada função em fonte e CIR. A saída passa pelo plano 243 após a última verificação. A seleção de argumentos tipados, parte da emissão e o vínculo dos endereços físicos continuam no host. O aceite depende de reconstruções completas, auditoria da ligação e reprodução externa. Ver [retomada](RECOVERY_PROMPT.md) e [prioridades](ROADMAP.md).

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

A revisão de 010d5eb identificou o risco de manter o estado e os recursos em C ao criar adaptadores por efeito. O plano 264 remove o laço por linha de `borrowed_extract` no caminho nativo. O C ainda prepara as regiões, trata falhas e garante a limpeza. O plano 263 cobre a sequência de emissão, mas `borrowed_encode` e `output_finish` ainda participam do fechamento e da publicação.

Cada entrada possui controle próprio. A extração é parte de `freestanding_process` (192). Tokens passam por `layout_validate_tokens` (190), e CIR por `native_process_cir` com o plano 237. Migrar a extração isoladamente mantém as três importações.

Funções alcançáveis segundo `sh tools/bootstrap/audit_host_closure.sh`, com sobreposição entre entradas

| Revisão | Tokens | CIR | Fonte | Comuns |
| --- | ---: | ---: | ---: | ---: |
| Base do diagnóstico | 314 | 257 | 152 | 151 |
| Candidato 264 | 313 | 256 | 151 | 150 |
| Publicação adiada | 312 | 256 | 151 | 150 |

A contagem estática inclui caminhos compartilhados. A retirada de uma importação exige verificar os símbolos e a execução do artefato ligado.
