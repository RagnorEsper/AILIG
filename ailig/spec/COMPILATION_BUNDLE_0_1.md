# AILIG Compilation Bundle 0.1

Status: recibo experimental `ailig.compilation-bundle/0.1` com manifesto
`ailig.bundle-manifest/0.1`.

## Modelo

O bundle nao cria um arquivo monolitico. Ele agrupa logicamente:

- modulo CIR canonico, identificado por `module_sha256`;
- source map separado, identificado por `source_map_sha256`;
- manifesto contendo somente esses dois hashes;
- `bundle_sha256`, hash canonico do manifesto.

Essa arvore de identidade permite armazenar modulo e mapa em cache por conteudo,
reutilizar a mesma CIR com evidencias auxiliares distintas e trocar uma geracao inteira
atomicamente por um unico hash de topo.

## Producao e verificacao

Rust expoe `compile_g_bundle`/`CompilationBundleReceipt`; Python expoe
`compile_g_bundle`. `schemas/bundle-manifest.schema.json` define o manifesto estrito.

`validate_compilation_bundle` valida novamente modulo e source map, exige o vinculo do
mapa ao modulo, recalcula os dois hashes filhos, compara o manifesto e por fim recalcula
o hash do bundle. Nenhum hash declarado e tratado como verdadeiro sem recomputacao.

## Invariantes

- modulo e source map continuam serializaveis e validaveis separadamente;
- identidade do bundle depende de ambos, mas nao altera o hash individual do modulo;
- manifesto nao contem caminhos mutaveis, timestamps ou dados nao deterministas;
- bundle so e aceito quando todos os quatro elos concordam;
- troca atomica, cache e rollback devem referenciar `bundle_sha256`, nunca um diretorio
  parcialmente escrito.

## Limites

- ainda nao ha armazenamento content-addressed ou protocolo de publicacao atomica;
- assinatura, proveniencia de build e politica de confianca pertencem a evidencias
  futuras, nao ao manifesto de identidade;
- bundles ainda nao possuem campanha mutacional diferencial propria.
