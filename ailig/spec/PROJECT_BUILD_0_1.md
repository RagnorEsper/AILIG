# AILIG Project Build 0.1

Status: contrato bootstrap normativo e reproduzível.

`ailig build PROJECT` produz `build/ailig-build.json`. O artefato autocontido inclui
manifesto, fonte, interface tipada, corpos CIR e source map, todos recalculados pelos
validadores Python/Rust. `build_sha256` cobre o documento completo.

Reprodutibilidade exige que o source map use o caminho lógico `entry` do manifesto,
nunca o caminho absoluto da máquina. Builds repetidos e cópias do mesmo projeto em
diretórios diferentes devem gerar bytes e hashes idênticos. A escrita é atômica.

O build 0.1 é uma representação portátil interpretável, não um executável nativo.
Backends portáteis e nativos futuros consumirão este artefato sem redefinir a fonte.

`ailig exec BUILD VALUES` valida integralmente o build, liga interface/corpos
incorporados, deriva argumentos e limites exatos e executa a CIR sem consultar a
fonte externa. A saída concisa preserva hashes do build, linked module e outcome.
`execute-project-build-0.1` expõe o `ailig.linked-execution-outcome/0.2` completo.
