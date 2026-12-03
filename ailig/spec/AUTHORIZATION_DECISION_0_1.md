# AILIG Authorization Decision 0.1

`ailig.authorization-decision/0.1` e uma decisao pura e autocontida. Ela incorpora um
recibo de aceitacao, uma politica de namespace e a capability solicitada.

Uma decisao e permitida somente quando:

- o principal aceito e o `owner` da politica;
- a acao assinada e igual a capability solicitada;
- a capability consta na politica.

Falhas produzem, nesta ordem, `principal_mismatch`, `action_mismatch` e
`capability_not_granted`. `allowed` deve equivaler a uma lista vazia e
`decision_sha256` vincula todos os inputs e o resultado. Avaliar esta estrutura nunca
executa a capability; um journal de autorizacao deve preceder qualquer efeito futuro.
