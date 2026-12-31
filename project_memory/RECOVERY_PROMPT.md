# Retomada

## Retomada em main — 2026-12-31

Retomar pela ponta atual de `main` e consultar o [PR #68](https://github.com/RagnorEsper/AILIG/pull/68) para o histórico da integração. Conferir os [planos 261 a 263](../bootstrap/native-module-semantics.txt). Inspecionar `borrowed_extract` e `borrowed_encode_path` em `tools/bootstrap/memory.inc` para migrar a aplicação dos eventos de linha e a finalização da saída. Usar o [fluxo de contribuição](../CONTRIBUTING.md) e conferir o CI do SHA candidato.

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

## Retomada AI SDK

Ler [plano SDK](../AILIG%20AI%20Integration%20SDK.md) e [guia SDK](../docs/sdk/README.md). Executar os testes Rust e de integração MCP descritos no guia. Conferir a CI do candidato. SDK-5 exige avaliação comparativa com modelos, controles e telemetria. Preservar gates, limites de execução e autorização externa.
