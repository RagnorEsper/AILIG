# AILIG Source Map 0.1

Status: recibo incorporavel experimental `ailig.source-map/0.1`.

## Objetivo

Relacionar operacoes da CIR aos nos AILIG-G que as originaram sem inserir metadados de
editor, caminhos locais ou coordenadas no modulo canonico. O source map e evidencia
auxiliar: nao concede autoridade de execucao e nao altera a identidade da CIR.

## Estrutura tipada

- `source`: nome logico fornecido pelo compilador;
- `module_sha256`: SHA-256 do JSON CIR canonico ao qual o mapa pertence;
- `operations`: entradas na mesma ordem das operacoes emitidas;
- `operation_id`: identidade exata da operacao CIR;
- `statement`: linha, coluna inclusiva e coluna final exclusiva do statement;
- `expression`: span da expressao, ausente para `result.return`.

Linhas e colunas sao 1-based e colunas contam caracteres Unicode. Consumidores devem
recusar a associacao se `module_sha256` diferir do hash recalculado do modulo.

## API Rust

`compile_g_with_source_map` retorna `CompilationReceipt` com modulo, validacao/hash e
mapa. `compile_and_execute_pure` inclui o mesmo mapa em seu recibo e continua executando
o `PureModule` tipado. Os tipos publicos sao `CompilationSourceMap`, `SourceMapEntry` e
`SourceLocation`.

`ArtifactKind::SourceMap` e os validadores `validate_source_map` verificam estrutura,
coordenadas positivas/ordenadas, IDs unicos e formato do hash. A validacao vinculada
`validate_source_map_for_module` recalcula o hash do modulo validado e exige igualdade
exata da sequencia de IDs/quantidade de operacoes. Forma valida isolada nao prova vinculo.

## Invariantes

- o JSON `ailig.module/0.1` nao recebe campo de source map;
- alterar `source` ou coordenadas nao altera o hash do modulo;
- cada operacao produzida por AILIG-G possui exatamente uma entrada ordenada;
- IDs e `module_sha256` ligam mapa e CIR deterministicamente;
- falha de compilacao nao produz mapa parcial.
- validacao vinculada recusa hash correto com ordem/IDs divergentes e vice-versa.

## Interoperabilidade

`schemas/source-map.schema.json` e o contrato JSON estrito. Rust serializa o tipo com
`CompilationSourceMap::as_value`; Python expoe `compile_g_with_source_map`. A campanha
`g_fuzz` compara documentos completos dos dois produtores em 200 programas gerados.

O corpus manual contem um mapa valido e recusas para hash malformado, coordenadas
invertidas, ID duplicado e campo desconhecido. `source_map_fuzz` gera pares modulo/mapa,
aplica dez estrategias deterministicas e compara a decisao vinculada Python/Rust.

## Limites

- nao mapeia tokens individuais ou argumentos separadamente;
- nao ha composicao de mapas entre macros, includes ou outros frontends.
