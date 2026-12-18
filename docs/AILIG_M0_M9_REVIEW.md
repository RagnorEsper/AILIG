# Revisão técnica M0–M9

Em 18/12/2026, a revisão partiu de `a6e3a30f076e14fdd72a581bb6ca628a198e9fa8` do [PR #10](https://github.com/RagnorEsper/AILIG/pull/10). Os dez registros de aceite permanecem vinculados às implementações que foram testadas.

## Alcance da revisão

| Marcos | Verificação | Limite |
|---|---|---|
| M0–M3 | Origem, revisões, critérios, referências locais e identidade dos workflows registrados | O histórico pertence a RagnorEsper/CDBOS-Parallel |
| M4–M6 | Evidências do backend, ABI, sincronização e imagem de laboratório | Testes ELF x86-64 e simulação não demonstram execução em dispositivos físicos |
| M7 | Existência de 19 testes Python e Rust citados pelo aceite | A ABI de capacidades continua restrita a Flow 0.5 |
| M8 | Revisão da instalação, diagnósticos, verificações negativas e reversão | Edição experimental de grafos puros em Linux x86-64 |
| M9 | Reconstrução do aceite com os relatórios arquivados dos dois sistemas e os hashes do candidato | Os resultados externos dos pacotes `a50f52f` valem somente para esses pacotes |

O comando `python -m tools.review` confere 33 critérios de M0–M6 e 67 registros de execução de M0–M8. A conferência offline valida os vínculos de revisão quando o registro contém o SHA do workflow. O comando não repete as execuções históricas nem baixa os ZIPs. A conformidade da versão atual é medida separadamente na CI.

## Correções e controles

- A comparação de artefatos JSON e resultados esperados distingue inteiros, booleanos e valores de ponto flutuante. Gerar outra matriz de perfis após alterar uma cópia preserva o contrato original.
- O validador de artefatos sem fontes exige metadados e intervalos válidos em cada entrada do mapa, mesmo quando seus hashes foram recalculados. As posições são inteiros positivos de 64 bits. A coluna final é exclusiva. A correspondência exata com o texto exige o fonte.
- O arquivo de dependências do fuzzing foi atualizado. A conformidade Rust usa `--locked` na compilação, análise e testes.
- A [matriz normativa](../ailig/spec/NORMATIVE_MATRIX_0_1.md) mantém abertas as lacunas `systems-effects` e `ai-graph-patch`. A [lista de critérios de publicação](../ailig/spec/AILIG_DEVELOPER_PREVIEW_GATES.md) permanece em vigor.

## Reprodução

Na raiz do repositório, com as dependências de desenvolvimento instaladas, execute os controles abaixo. Os testes de paridade usam o binário gerado no primeiro passo.

```sh
cargo build --locked --manifest-path ailig/validator-rs/Cargo.toml --bins
cargo test --locked --manifest-path ailig/validator-rs/Cargo.toml
cargo check --locked --manifest-path ailig/validator-rs/fuzz/Cargo.toml
python -m tools.review
python -m unittest tools.test_review tools.m9.test_migration ailig.tests.test_milestone_review
python -m unittest discover -s ailig/packaging -p 'test_*.py'
python -m ailig.normative_matrix_0_1 --check
python -m ailig.language_inventory_0_1 --check
```

Em Linux x86-64, rode também os testes de `docs/fixtures` e as verificações de ABI e de operações atômicas. A CI completa inclui os grupos Python nos dois sistemas, as campanhas diferenciais e a construção dos pacotes.

## Referência para a comparação

O [PR #11](https://github.com/RagnorEsper/AILIG/pull/11) passou nas [nove verificações aplicáveis](benchmarks/reference.json) em `315ee5f8419def6955243b60da9113c21cc3437d`. A árvore Git de `ailig/` é `893ea5d61197f60bed4bf769e621c3db22f37df7`. Verifique-a com `git rev-parse HEAD:ailig`.

O [piloto comparativo](benchmarks/README.md) usa essa revisão. Se o código mudar, revalide a nova revisão. A assinatura oficial e a revisão de redistribuição continuam pendentes.
