# AILIG Project Testing 0.1

Status: contrato bootstrap normativo.

`ailig test PROJECT` carrega `tests/*.json` em ordem lexical, valida cada
`ailig.test-case/0.1`, executa a função indicada e produz um
`ailig.test-report/0.1` hash-bound. O processo retorna 0 somente quando todos passam.

Casos 0.1 aceitam argumentos escalares `bool`/`i64` e expectativa de sucesso com
valor escalar. O relatório liga projeto, casos, resultados totais e transações por
SHA-256, inclui contagens recalculáveis e ordenação determinística. Extensões futuras
adicionarão expectativas de falha, fixtures e capacidades sem alterar este contrato.
