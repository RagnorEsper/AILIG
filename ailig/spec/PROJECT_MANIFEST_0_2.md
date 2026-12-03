# AILIG Project Manifest 0.2

Status: contrato bootstrap normativo multifonte.

`ailig.project/0.2` preserva nome, linguagem, perfil e entrypoint do manifesto 0.1 e
adiciona:

- `version`: SemVer 2.0.0 canônico;
- `sources`: caminhos AILIG relativos, seguros, únicos e ordenados;
- `entry_module`: declaração de módulo que exporta o entrypoint.

O manifesto não descobre arquivos implicitamente. Adicionar, remover ou reordenar uma
fonte altera ou invalida `project_sha256`. Caminhos absolutos, `..`, barras invertidas,
duplicatas e listas fora de ordem são rejeitados.

O formato 0.2 é um novo contrato e não reinterpreta `ailig.project/0.1`. Dependências
externas serão adicionadas somente depois que o build multifonte autocontido estiver
validado.
