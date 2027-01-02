# Estado em 02/01/2027

O candidato posterior ao PR #74 eliminou os 20 callbacks C de regra. A [auditoria de dependências](AUDITORIA_HOST_2027_01_02.md) registra 291 funções C alcançáveis e 134 compartilhadas. A execução fixa dispensa provedor e descritor de publicação. As três entradas externas continuam necessárias. O M9 fixado reproduziu o primeiro estágio hospedado. A ligação direta ainda retorna 1. Os estágios 2 e 3 e a reprodução independente do candidato seguem pendentes.

A linha de desenvolvimento é `main`. O [PR #68](https://github.com/RagnorEsper/AILIG/pull/68) reúne os PRs #45 a #67. Consulte os resultados do CI associados ao SHA em análise. O [registro de integração](INTEGRATION_2026-12-30.md) descreve a base anterior.

Na extração nativa, o plano 134 consome os eventos de cabeçalho do módulo. O plano 134 também calcula os intervalos das funções, aloca os blocos e conta operações. Na leitura CIR, o plano dimensiona a arena inteira e grava nomes, aridades e indicadores. Em fonte, o plano 264 aplica os eventos agendados pelo plano 134. O caminho CIR ainda tem controle próprio.

O plano 244 verifica o limite de 1 MiB e rejeita NUL antes de reservar a cópia. O plano 244 entrega o comprimento e a contagem de linhas ao adaptador do plano 99 sem uma segunda contagem.

O plano 192 cria a região de trabalho nativa. O plano 219 libera o mesmo descritor sem reconstruí-lo a partir do ponteiro.

O plano 219 coordena a liberação dos quatro recursos temporários de freestanding_process. As três entradas do host permanecem necessárias.

O plano 192 mantém o programa restante e a fase numa região de duas palavras. O host ainda executa as operações e gerencia os buffers.

A [auditoria de alcance](../tools/bootstrap/audit_host_closure.sh) identificou 134 funções C compartilhadas pelas três entradas com GCC 14.2. O total inclui referências por ponteiro e depende do compilador. O teste de ligação sem C continua em `audit_host.sh`.

## M10 em desenvolvimento

M10-A concluído no Linux x86-64. M10-B em andamento, com partes de M10-C e M10-D já migradas. No [leitor nativo](../bootstrap/README.md), os planos 259, 261 e 258 cobrem assinaturas, semântica e proveniência. O [plano 261](../bootstrap/native-module-semantics.txt) cabe nas oito regiões V5.

| Importação do host C | Trabalho restante |
| --- | --- |
| `layout_freestanding_source` | Finalizar a extração e conversão de fontes freestanding |
| `layout_validate_tokens` | Concluir a validação do fluxo de tokens |
| `layout_process_cir` | Concluir a leitura, validação e emissão a partir de CIR |

Os [planos 262 e 263](../bootstrap/native-module-semantics.txt) resolvem os tipos dos parâmetros por bloco e a sequência de emissão até o fechamento de cada função em fonte e CIR. A saída passa pelo plano 243 após a última verificação. A montagem e a liberação física dos buffers continuam no host. O aceite depende de reconstruções completas, auditoria da ligação e reprodução externa. Ver [retomada](RECOVERY_PROMPT.md) e [prioridades](ROADMAP.md).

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
