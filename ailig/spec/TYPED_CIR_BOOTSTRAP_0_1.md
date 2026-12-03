# Typed CIR Bootstrap 0.1

Status: representacao interna experimental para o subconjunto `profile: pure`.

## Decisao

JSON `ailig.module/0.1` continua sendo a fronteira canonica para serializacao, hash,
evidencia e interoperabilidade. A representacao Rust tipada nao cria um novo formato e
nao altera o hash. Documentos recebidos continuam sendo projetados somente depois da
validacao fail-closed; o parser AILIG-G, por outro lado, constroi a mesma representacao
tipada diretamente e a serializa apenas na fronteira JSON publica.

## Modelo inicial

`src/cir.rs` define tipos internos para:

- `ValueType`: `i32`, `i64` e `bool` executaveis no perfil puro 0.1;
- `Literal`: inteiro verificado ou booleano;
- `Port`: nome, tipo, origem e literal opcionais;
- `Operation`: id, opcode, inputs e outputs;
- `PureModule`: id, entrypoints, ordem explicita e mapa deterministico de operacoes.

O executor consome integralmente a projecao para identidade, entrypoint, operacoes,
portas, origens, literais, tipos e retorno. Depois da construcao tipada, a avaliacao nao
consulta mapas JSON; o documento original permanece apenas para o hash canonico.

`compile_g_typed` constroi `PureModule`, `Operation`, `Port`, `Literal`, `ValueType` e
`Opcode` durante o parse. `compile_g` converte esse resultado para o JSON canonico,
executa a validacao normativa e preserva integralmente a API publica 0.1. Assim JSON e
formato de intercambio e evidencia, nao estado intermediario do compilador embutido.

A API incorporavel `compile_and_execute_pure` executa essa sequencia como uma unica
transacao: parse tipado, serializacao/validacao canonica, hash e execucao do mesmo
`PureModule`. O recibo retorna modulo, identidade e documento de execucao; um tipo de
erro soma `GDiagnostic` e `ApiError` sem apagar fase, codigo ou linha.

A sintaxe humana passa antes por `ailig.g-ast/0.1`, documentada em
`AILIG_G_AST_0_1.md`. Spans e tokens pertencem a AST; a CIR recebe somente nomes,
tipos, literais e opcodes ja baixados e permanece independente da apresentacao textual.

Opcodes executaveis sao variantes do enum `Opcode`, eliminando despacho interno por
strings. Um opcode validado mas ainda nao implementado e mantido como
`Unsupported(String)` para que a recusa preserve seu nome e permaneça diagnostica.

## Invariantes

- documentos JSON chamam o validador CIR antes da projecao tipada;
- o parser direto serializa e valida o modulo tipado antes de entrega-lo pela API;
- perfis com efeitos sao recusados pela projecao pura;
- nenhuma estrutura tipada e parte da API publica 0.1;
- JSON original continua sendo usado para SHA-256 canonico;
- caminho transacional e caminho publico legado devem produzir modulo e execucao
  estruturalmente identicos;
- extensoes seguintes devem preservar documento `ailig.execution/0.1`, trace e regras
  de overflow, com diferencial Python/Rust como gate.
