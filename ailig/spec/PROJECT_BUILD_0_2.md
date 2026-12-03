# AILIG Project Build 0.2

Status: contrato bootstrap normativo multifonte.

`ailig build PROJECT` reconhece `ailig.project/0.2`, lê exatamente os caminhos listados
no manifesto e produz `build/ailig-build.json` com schema `ailig.project-build/0.2`.

O artefato contém manifesto, bytes e SHA-256 de todas as fontes, interface CIR ligada,
corpos, mapa `module::function -> símbolo`, source map por arquivo e identidade integral.
Sua validação recompila todas as fontes nas implementações Python/Rust e exige igualdade
de todos os membros derivados.

Somente o entrypoint indicado permanece exportado depois do linking. O build pode ser
executado com `ailig exec` ou `execute-project-build-0.2` depois que fontes e manifesto
externos forem removidos. Ordem do filesystem e caminho absoluto não participam dos
bytes, portanto realocar o mesmo projeto preserva o build integral.

O formato 0.1 continua válido e é despachado pelo campo `schema`; não existe upgrade
implícito nem interpretação híbrida.
