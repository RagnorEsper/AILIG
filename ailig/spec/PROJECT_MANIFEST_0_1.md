# AILIG Project Manifest 0.1

Status: contrato bootstrap normativo.

`ailig-project.json` descreve a unidade mínima reproduzível de desenvolvimento.
O documento usa schema fechado, identidade SHA-256 canônica e não concede efeitos.

Campos normativos:

- `name`: identificador portátil em minúsculas, com até 64 bytes ASCII;
- `language`: versão textual AILIG-G, atualmente `0.2`;
- `profile`: perfil do projeto, atualmente `pure`;
- `entry`: caminho relativo seguro terminado em `.ailig`;
- `entrypoint`: função inicial, convencionalmente `main`;
- `read_only`: sempre `true`;
- `project_sha256`: hash canônico de todos os campos anteriores.

Caminhos absolutos, barras invertidas, segmentos vazios, `.` e `..` são recusados.
Python e Rust constroem e validam o mesmo documento. O corpus de conformidade contém
um manifesto positivo e adulteração negativa do hash.
