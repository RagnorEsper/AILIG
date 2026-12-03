# ADR-0006: nomes estáveis das representações e linhagem da CIR

Status: aceita em 2026-07-30.

## Contexto

O bootstrap implementou `AILIG-G` como sintaxe textual humana. Um documento de
pesquisa anterior reutilizou o mesmo nome para um protocolo de edição de grafos e
chamou a forma humana de `AILIG-H`. Manter os dois significados tornaria ferramentas,
documentação e dados de treinamento ambíguos. As versões 0.1, 0.2 e 0.3 da CIR também
precisam expressar evolução, não três linguagens concorrentes.

## Decisão

- `AILIG-G` continua sendo a sintaxe textual humana, determinística e projetável sem
  perda, conforme o Charter e a implementação existente.
- `AILIG-Graph/Patch` é o protocolo estruturado de edição por identidade usado por
  IAs e ferramentas. Ele não é uma sintaxe alternativa nem concede autoridade.
- `AILIG-CIR` é a representação canônica autoritativa. A linhagem atual é:
  - 0.1: módulo canônico bootstrap e protocolo de efeitos;
  - 0.2: tipos, corpos lineares e ligação de chamadas puras;
  - 0.3: controle estruturado acíclico, chamadas ligadas e contrato de memória.
- Versões de artefato permanecem explícitas e podem coexistir. Conversão exige
  lowering ou upgrade validado; nenhum consumidor deve inferir a versão.
- `OPERATION_REGISTRY_0_3.json` passa a ser a fonte normativa dos conjuntos de
  admissão 0.3. Testes comparam esse registro aos schemas e aos validadores Python e
  Rust.

## Consequências

- O documento histórico de pesquisa deve ser lido com esta correção de nomenclatura.
- Ferramentas existentes de `AILIG-G` permanecem compatíveis.
- Novas operações exigem mudança no registro, schema, implementações e corpus no
  mesmo conjunto de testes.
- A unificação em um artefato de módulo 0.3 completo continua sendo trabalho futuro;
  esta decisão não afirma que todos os componentes 0.3 já estão integrados.
