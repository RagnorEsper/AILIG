# Retomada

Conferir borrowed_cir_results e memory_decode_oracles ao modificar os planos 196 e 197. Usar o PR #71 como referência validada com host C.

## Retomada em main — 2026-12-31

Consultar source_arena_oracle antes de modificar o plano 134. Os caminhos de fonte e CIR alocam a arena inteira. Conferir também cir_arena_oracle.

Conferir borrowed_header_oracle e o modo de agendamento do plano 134 antes de migrar os eventos de função.

Usar normalized_source_oracles e o leitor portátil como referência ao integrar a normalização com o índice de linhas.

Verificar workspace_oracles em test_json.c ao alterar o layout dos módulos ou os modos de inicialização do plano 192.

Validar a liberação de recursos com o teste de propriedade em modo --validate sobre bootstrap/storage/cell_mark.ailig.

Consultar os testes de transição do plano 192 em `tools/bootstrap/test_machine.c` antes de alterar o controle de publicação.

Executar `sh tools/bootstrap/audit_host_closure.sh` e confrontar os callbacks comuns com os efeitos de `freestanding_process` em `memory.inc`. O plano 134 já encaminha salto, desvio e retorno ao plano 204.

Retomar pela ponta atual de `main` e consultar o [PR #68](https://github.com/RagnorEsper/AILIG/pull/68) para o histórico da integração. Conferir os [planos 261 a 263](../bootstrap/native-module-semantics.txt). Inspecionar `borrowed_extract` e `borrowed_encode` em `tools/bootstrap/memory.inc` para migrar a aplicação dos eventos de linha e a finalização da saída. Usar o [fluxo de contribuição](../CONTRIBUTING.md) e conferir o CI do SHA candidato.

M10 segue aberto com três imports C. Ver [integração e CI](INTEGRATION_2026-12-30.md) e [evidência funcional](../bootstrap/native-module-semantics.txt).

Leia [identidade](PROJECT_IDENTITY.md), [estado](CURRENT_STATE.md),
[histórico](PHASE_HISTORY.md), [decisões](ARCHITECTURAL_DECISIONS.md) e
[roadmap](ROADMAP.md). Confira `git status`, `git rev-parse HEAD`, a base e
os PRs abertos. Registre o SHA a que cada resultado pertence.

Na raiz, com as dependências de desenvolvimento instaladas, execute

```sh
cargo build --locked --manifest-path ailig/validator-rs/Cargo.toml --bins
python -m unittest ailig.tests.test_composition_0_4
python -m ailig.normative_matrix_0_1 --check
python -m ailig.language_inventory_0_1 --check
python -m unittest discover -s docs/fixtures -p 'test_ailig_m4_scalar.py'
```

Use Linux x86-64 com GNU binutils para a suíte ELF. Atualize o histórico e
os vínculos quando mudar a fase. Regenere as evidências afetadas antes do
commit e confira a CI do próprio candidato.

Para a próxima migração, comparar aceitação, rejeições e bytes emitidos contra a referência. Auditar os objetos ligados antes de remover qualquer importação da lista. As duas cadeias limpas do M10-E e a reprodução externa são verificações separadas.

Registrar resultados por revisão no histórico. Substituir instruções superadas neste arquivo e atualizar somente os índices afetados.

## Próxima migração (após PR #72)

Inspecionar `borrowed_extract` em tools/bootstrap/memory.inc.
O próximo plano sugerido é 264: aplicação nativa dos eventos de linha
(SRC_FN / SRC_BLOCK / SRC_LET / terminadores) usando regiões já alocadas
pelo plano 134/192. Manter comparação diferencial contra a referência
portátil antes de remover qualquer chamada C restante no caminho de extração.
