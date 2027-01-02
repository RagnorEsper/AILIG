# Retomada

Começar pela [auditoria atualizada](AUDITORIA_HOST_2027_01_02.md). Os 20 callbacks de passo foram removidos. Verificar `NativeTests.test_native_plan_bindings`, os dois geradores com `--check`, a CI do SHA e a ligação direta usando assembly e objeto do mesmo estágio. Usar `from_m9.sh --stage1-only` com os dois diretórios antes da opção para diagnóstico. A prova completa exige duas reconstruções e comparação dos estágios 2 e 3.

## Retomada após os planos 265 e 266 — 02/01/2027

1. Confira o [estado](CURRENT_STATE.md) e o resultado do SHA em análise. Refaça `audit_host_closure.sh --detail` e a ligação direta. Referência local de 282 funções, 120 compartilhadas e três importações.
2. Leia `freestanding_lifetime`, `memory_document_route`, `interface_types_plan` e `canonical_order_plan`. O modo 5 de 192 usa as oito regiões apenas na primeira chamada de CIR de memória. Na interrupção use o modo 4 com o conjunto de sete regiões da retomada. Os formatos antigos de 192 ficam como oráculos.
3. Comece por `borrowed_bind_arena`, `borrowed_decode_path`, `borrowed_check` e os consumidores de `p->blocks`. Faça com que a próxima fase receba índices validados, inclusive depois de uma realocação. O módulo e a arena de blocos já têm donos distintos. Preserve os contratos dos planos 256 e 261.
4. Valide `freestanding_lifetime_oracles`, `borrowed_descriptor_route_oracles`, `packed_interface_oracles`, `canonical_order_oracles` e os testes de falha de alocação. A ordenação lê bytes e precisa de V3. Compare as duas rotas de entrada, a referência portátil e as saídas AMD64.

## Testes dos planos anteriores

Consultar source_arena_oracle antes de modificar o plano 134. Os caminhos de fonte e CIR alocam a arena inteira. Conferir também cir_arena_oracle.

Conferir borrowed_header_oracle e o modo de agendamento do plano 134 junto com source_effect_oracle ao alterar os eventos de função.

Usar normalized_source_oracles e o leitor portátil como referência ao integrar a normalização com o índice de linhas.

Verificar workspace_oracles em test_json.c ao alterar o layout dos módulos ou os modos de inicialização do plano 192.

Validar a liberação de recursos com o teste de propriedade em modo --validate sobre bootstrap/storage/cell_mark.ailig.

Consultar os testes de transição do plano 192 em `tools/bootstrap/test_machine.c` antes de alterar o controle de publicação.

Executar `sh tools/bootstrap/audit_host_closure.sh --detail` e conferir zero callbacks C de regra e revisar os efeitos de `freestanding_process` em `memory.inc`. O plano 134 já encaminha salto, desvio e retorno ao plano 204.

Conferir a revisão e a CI antes de retomar. Confirmar que a ação 264 existe em selector_registry.py. Ela já aplica SRC_FN, SRC_ENTRY, SRC_BLOCK, SRC_LET e terminadores após agendamento (134) e vinculação (256). Comparar com o leitor portátil, incluindo linhas truncadas, falhas de alocação e nova tentativa.

Seguir o [roteiro estrutural](ROADMAP.md). O plano 243 já verifica a saída privada no encerramento. Executar test_output com --shared para verificar a ausência de publicação durante a revalidação. Migrar a montagem em borrowed_encode e a propriedade dos buffers ainda criados por output_buffer e liberados por discard_json. A máquina V5 só aceita regras puras e um provedor de memória. Cada efeito que manipula ponteiros ainda precisa de representação por regiões e deslocamentos. Conferir separadamente os executores de check_cir.inc e scopes.c. Seguir o [fluxo de contribuição](../CONTRIBUTING.md).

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
