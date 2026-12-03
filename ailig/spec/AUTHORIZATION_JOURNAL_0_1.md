# AILIG Authorization Journal 0.1

Toda decisao valida e persistida por criacao exclusiva em
`authorization-records/<decision_sha256>.json`. Decisoes permitidas recebem um ticket
com vida de 1 a 300 segundos; negacoes recebem `ticket: null`.

O registro e sincronizado antes de ser devolvido. Assim, nenhum consumidor pode obter
ticket antes de existir evidencia duravel da autorizacao. Repetir a mesma decisao falha
de modo fechado. O ticket ainda nao executa efeitos; ele sera apenas uma entrada para o
futuro broker supervisionado.

Ticket e record possuem schemas estritos e hashes canônicos independentes. O record
valida a decisao incorporada e exige que ticket, quando permitido, repita exatamente
decision, principal, namespace, capability e `recorded_at` como `issued_at`.

O comando Rust `authorization-record ROOT DECISION NOW TTL` usa a mesma representacao
persistente da API Python. Nenhuma traducao, banco auxiliar ou conversao de hash e
necessaria para os dois runtimes compartilharem o journal.
