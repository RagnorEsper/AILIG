# AILIG Mutation Recovery Audit Trust Session Journal 0.1

Recibos de abertura sao publicados em
`mutation-recovery-audit-trust-sessions/<receipt_sha256>.json` por escrita temporaria
sincronizada e hard link exclusivo. Politicas diferentes produzem identidades diferentes;
aberturas equivalentes convergem ao mesmo recibo idempotente.

O journal deliberadamente nao adiciona timestamp, sequencia ou nonce: ele registra quais
politicas/invariantes foram observadas, nao quantas vezes nem em qual ordem. Recuperacao
e ordenada e fail-closed diante de arquivo parcial, nome divergente, hash adulterado ou
conflito. Nenhum recibo cria autoridade de auditoria ou mutacao.
