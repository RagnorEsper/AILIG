# Estado em 15/12/2026

O [M4](../docs/AILIG_M4_ACCEPTANCE.json) chegou à `main` em `930bc47`.
A correção em revisão preserva a distinção de operandos, valida arrays,
classifica orçamentos e restringe a emissão escalar à ABI e aos efeitos suportados.
O [PR #3](https://github.com/RagnorEsper/AILIG/pull/3) desenvolve o M5.
Consulte a [matriz normativa](../ailig/evidence/normative_matrix_0_1.json)
e a [retomada](RECOVERY_PROMPT.md). O avanço de um subconjunto requer
evidência própria e mantém os critérios de lançamento independentes.

A branch do M5 compõe CAS, aritmética, desvios e junções com referências
únicas na pilha. Execute também `sh docs/fixtures/check_ailig_m5_atomic_u64.sh`.
O próximo passo é formalizar o compartilhamento em memória estruturada e
separar o contrato de dispositivos. O marco continua em andamento.
