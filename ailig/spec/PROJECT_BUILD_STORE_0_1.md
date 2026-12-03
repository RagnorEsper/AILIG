# AILIG Project Build Store 0.1

Status: contrato bootstrap de distribuição local.

Um build validado é instalado em:

`STORE/PROJECT_NAME/BUILD_SHA256/ailig-build.json`

O nome vem do manifesto incorporado e a versão é a identidade canônica integral do
build. Assim, builds diferentes coexistem, reinstalar os mesmos bytes é idempotente e
nenhuma seleção implícita de "última versão" altera a execução.

`ailig install BUILD STORE` valida integralmente o build antes da escrita atômica.
Diretórios intermediários que já existam devem ser diretórios reais; links simbólicos,
arquivos e outros redirecionamentos são recusados. Um destino existente só é aceito se
contiver exatamente o mesmo documento validado.

`ailig installed STORE` lista builds válidos em ordem lexical de nome e identidade.
`ailig exec-installed STORE NAME BUILD_SHA256 VALUES` exige uma identidade completa e
executa a mesma CIR incorporada usada por `ailig exec`.

Aliases explícitos ficam em `STORE/PROJECT_NAME/.refs/ALIAS` e contêm exatamente um
`BUILD_SHA256` seguido de newline. `pin` cria ou move a referência atomicamente,
`aliases` lista referências válidas e `exec-alias` resolve e revalida o build antes de
executá-lo. Não existe alias implícito.

`uninstall` exige nome e hash completos, revalida o build e recusa remover uma versão
referenciada. `unpin` é a etapa explícita para liberar a versão. Ambas removem somente
arquivos que administram e preservam arquivos ou diretórios desconhecidos.

O store 0.1 é local. Assinaturas, origem remota e coleta automática de versões não
referenciadas pertencem a contratos posteriores.
