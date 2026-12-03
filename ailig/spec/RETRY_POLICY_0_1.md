# AILIG Retry Policy 0.1

Politica declarativa, nao executora, inicialmente limitada a `namespace.read`. Somente
`authorization_unavailable` e `store_unavailable` podem ser repetidos. Tentativas,
delay inicial, multiplicador inteiro e delay maximo possuem limites normativos.

Esta versao nao dorme, nao agenda e nao repete efeitos. Leituras nao exigem chave de
idempotencia; qualquer futura operacao mutavel devera usar outro perfil que a exija.

`plan_retry(policy,outcome)` e uma transformacao pura. Produz decisao, motivo e lista
finita de delays; nao consulta tempo nem executa a lista. `max_attempts` inclui a
tentativa que gerou o outcome, portanto a lista possui no maximo `max_attempts-1` itens.
