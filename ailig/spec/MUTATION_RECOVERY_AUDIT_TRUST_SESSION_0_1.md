# AILIG Mutation Recovery Audit Trust Session 0.1

A sessao carrega uma politica local uma unica vez. O caminho deve apontar para arquivo
regular, nao symlink, com no maximo 65536 bytes. O JSON e a politica sao validados e
`policy_sha256` deve coincidir com a identidade esperada fornecida pelo bootstrap.

A politica validada e copiada para memoria e nao e relida durante avaliacoes. Trocas,
exclusoes ou edicoes posteriores do arquivo afetam apenas uma futura sessao, que deve
apresentar novamente o hash esperado. A sessao nao observa chaves privadas, nao aceita
principals e nao concede autoridade de mutacao.
