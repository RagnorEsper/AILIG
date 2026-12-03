# Projetos estruturados experimentais

```text
ailig structured new meu-projeto
ailig structured check meu-projeto
ailig structured fmt --check meu-projeto
ailig structured test meu-projeto
ailig structured run meu-projeto "[]"
ailig structured build meu-projeto
ailig exec meu-projeto/build/ailig-runtime.json "[]"
```

O exemplo retorna 42. Os comandos usam o executável Rust e não exigem scripts
internos, Python ou Cargo. O diretório pai deve existir; new recusa diretórios
existentes. ailig-project.json contém os testes declarativos e os limites. O
projeto inicial é puro e tem uma fonte. Dependências e I/O ficam fora deste
incremento. Projetos legados mantêm os comandos anteriores.

## Edição e formatação

O manifesto é imutável e vincula os bytes UTF-8 exatos da fonte. Depois de editar,
use `ailig structured seal meu-projeto`, seguido de test e build. seal recompila
antes de atualizar os hashes; falha de compilação preserva o manifesto anterior.
seal não altera resultados esperados nem afirma que os testes passaram. Mudanças
na assinatura podem exigir novos argumentos tipados nos testes. Para alterar os
campos do próprio manifesto, use o builder da API e recalcule sua identidade.

`ailig structured fmt meu-projeto` formata a fonte e informa requires_seal.
`ailig structured fmt --check meu-projeto` confere sem escrever e retorna 1 se
houver mudança. Nenhum deles atualiza o manifesto automaticamente.

## Executar o artefato sem o projeto

```text
ailig exec program.json arguments.json
```

program.json deve ser um ailig.structured-runtime-artifact/0.3. arguments.json
contém um array de valores tipados com type_sha256 e value, correspondentes aos
parâmetros exportados. Esses argumentos diferem dos valores sem tipos dos projetos
legados. Para o exemplo sem parâmetros, passe [] como JSON inline ou em arquivo.

exec valida hashes, CIR, mapa de origem e limites antes de executar. Não precisa
de fonte, manifesto, store, Python ou Cargo. A saída inclui status,
artifact_sha256, linked_sha256 e outcome_sha256. Sucesso inclui value e
type_sha256; falha semântica inclui failure. Como nos comandos legados, um
outcome de falha pode ter exit code zero: o consumidor deve conferir status.
Artefatos inválidos produzem erro e exit code 2.

structured run imprime o outcome completo, com receipt/result/value ou failure.
structured test retorna 1 quando o resultado difere do esperado; erros de entrada
ou compilação retornam 2.

A preparação explícita de baixo nível continua disponível, imprimindo JSON:

```text
ailig build-structured-project-0.3 manifest.json source.ailig
ailig build-structured-runtime-artifact-0.3 build.json
```

Salve a saída como UTF-8. Os comandos comuns new/check/build usam os contratos
legados; a família structured é explícita.

## Caminhos, relatórios e confiança

Os caminhos da fonte devem ser relativos, sem segmentos vazios, ponto,
ponto-ponto, barra invertida ou caracteres especiais de caminhos Windows. Nomes
de dispositivos reservados, controles e segmentos terminados em ponto ou espaço
são recusados. O caminho canônico precisa permanecer na raiz do projeto. Essa
checagem não é um isolamento contra processos que alterem links e caminhos
simultaneamente; o runtime puro não recebe acesso a arquivos.

`test-structured-project-0.3 build.json manifest.json` confere os campos e hash
do build, seu vínculo de limites/entrada/proveniência com o manifesto, a validade
do runtime e a concordância entre interface/corpos duplicados e CIR ligado.

Isso detecta corrupção e substituições inconsistentes, inclusive algumas que
recalculam o hash externo. Hashes do mesmo produtor não são assinatura de
confiança nem provam correspondência entre CIR e fonte. Para essa prova, use
validate_structured_project_build_0_3 com a fonte exata: ele recompila e compara
o build completo. Um terceiro pode fabricar hashes autoconsistentes. O runtime
continua experimental, sem I/O e sem promoção da Developer Preview.
