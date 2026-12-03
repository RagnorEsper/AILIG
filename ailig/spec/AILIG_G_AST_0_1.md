# AILIG-G Typed AST 0.1

Status: representacao interna experimental, identificada por `ailig.g-ast/0.1`.

## Finalidade

A AST representa a forma humana AILIG-G sem transformar texto diretamente em CIR e
sem tornar detalhes de sintaxe parte do runtime. Ela e tipada no subconjunto bootstrap
e preserva coordenadas para diagnosticos, ferramentas de edicao e patches futuros.

## Nos

- `AstModule`: identidade, statements e span da declaracao de modulo;
- `Statement::Let`: nome, `i32`/`i64`/`bool`, expressao e span completo;
- `Statement::Return`: valor retornado e span completo;
- `ExpressionKind::Literal`: booleano ou texto inteiro ainda nao reduzido;
- `ExpressionKind::Call`: opcode textual e argumentos SSA;
- `SourceSpan`: linha, coluna inicial inclusiva e coluna final exclusiva, baseadas em 1.

O literal inteiro permanece texto na AST para que overflow seja diagnostico do lowering
tipado, nao falha acidental do tokenizer. A CIR continua contendo somente valores ja
verificados.

## Pipeline

1. lexer/parser reconhece um statement e produz seu no com spans;
2. visitante de lowering valida nomes, aridade, referencias e tipos na ordem da fonte;
3. o no validado gera `PureModule`/`Operation`/`Port` tipados;
4. a fronteira publica serializa CIR canonica, valida, calcula hash e pode executar.

A visita incremental e intencional: preserva a precedencia fail-closed historica. Um
erro semantico na linha N deve vencer um erro sintatico posterior, como ocorria antes da
AST. A campanha de 1.000 fontes invalidas bloqueia drift de codigo e linha.

## Limites 0.1

- AST e interna e nao faz parte de `ailig.rust-api/0.1`;
- comentarios e linhas vazias nao geram nos;
- `GDiagnostic` publica linha e colunas opcionais, mas a AST completa permanece interna;
- ainda nao ha recuperacao de multiplos erros;
- AST nao e formato persistente, hashavel ou autoridade de execucao.

O lowering pode produzir o recibo auxiliar descrito em `SOURCE_MAP_0_1.md`; isso nao
torna spans parte da CIR nem da AST uma autoridade persistente.
