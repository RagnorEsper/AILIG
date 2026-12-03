# AILIG Mutation Recovery Scan Selection 0.1

A consulta nunca escolhe implicitamente o record mais novo. O consumidor deve fornecer
`context_sha256` e `storage_epoch_sha256` completos. O journal valida integralmente todos
os records antes do filtro, ordena correspondencias por `record_sha256` e produz um
artefato canonico protegido por `selection_sha256`.

`matched=true` exige ao menos um record e todos devem ter exatamente o contexto e a
epoca solicitados. Ausencia e representada por `matched=false` e `records=[]`; portanto,
um estado antigo ou desconhecido nao pode ser tratado silenciosamente como evidencia do
estado atual. Hash malformado, record corrompido, ordem divergente e mistura de bindings
falham fechados.
