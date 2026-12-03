# AILIG Project Testing 0.2

Status: contrato bootstrap normativo multifonte.

`ailig test PROJECT` valida o manifesto 0.2, lê exatamente as fontes declaradas,
constrói uma única vez `ailig.project-build/0.2` e executa os casos ordenados por nome.
Os casos continuam no formato `ailig.test-case/0.1`; nesta etapa cada caso deve usar o
entrypoint declarado pelo projeto e argumentos escalares `bool`/`i64`.

O relatório `ailig.test-report/0.2` contém as identidades do projeto e do build. Cada
resultado liga `test_sha256` a `outcome_sha256`; contagens, ordem e identidade do
relatório são recalculadas por validadores independentes Python e Rust. Não há relógio,
caminho físico ou outra entrada ambiental na identidade.

Projetos `ailig.project/0.1` continuam produzindo `ailig.test-report/0.1`. O despacho é
feito pelo campo `schema`, sem upgrade implícito.
