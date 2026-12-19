# Etapa 1B · Avaliação de manutenção entre módulos

O [protocolo](TASKS.md) cobre uma regressão introduzida para o ensaio, duas mudanças de interface, uma refatoração, uma transferência entre células e um pedido sem política de tarifa. O ponto de partida é o banco de oito células do [controle anterior](../bank/README.md). Os módulos alterados são materializados em memória pelo [gerador corrigido](../../tools/maintenance/solution.py).

## Resultados

| Etapa | Pacotes e consumidor alterados | Primeira resposta | Após correções |
|---|---|---|---|
| 1 · Quota inclusiva | bank.quota | Aprovada | 131 casos |
| 2 · Consulta com máscara | bank.index e bank.transaction | Rejeitada | 131 casos |
| 3 · Soma reutilizável | bank.sum, bank.quota e bank.transaction | Aprovada após corrigir a etapa 2 | 131 casos |
| 4 · Transferência | bank.transfer e bank.transaction | Aprovada após corrigir a etapa 2 | 131 casos |

A primeira falha na etapa 2 foi uma variável local duplicada. A primeira correção revelou duas chamadas sem o argumento de estado. O [código inicial](../../tools/maintenance/changes.py) permanece congelado e o [ajuste](../../tools/maintenance/solution.py) aplica as duas correções. A sequência completa exigiu reparo. Não se pode interpretar as quatro etapas como tentativas independentes.

As quatro versões usam as mesmas 131 entradas, com resultados esperados próprios. São 524 comparações por executor. A reversão recupera as três versões anteriores pelo conteúdo dos pacotes e repete 393 comparações. O [relatório](report.json) registra os módulos afetados e as identidades de compilação, resolução e execução. As duas migrações rejeitam as quatro combinações incompatíveis de consumidor e fornecedor.

O caso diagnóstico reproduz uma escrita que deixa a soma exatamente no limite. O teste verifica a recusa antes do reparo e a aceitação depois. A [resposta ao pedido de tarifa](answers.json) adia a implementação e solicita os critérios em falta. A automação confere o módulo diagnosticado, a decisão, a presença de uma pergunta e a preservação do modo 5. A adequação da pergunta requer julgamento humano.

## Separação e limites

O commit `db8f8d2` fixou o protocolo, o oráculo e o compromisso dos resultados. O commit `c859e41` fixou as respostas iniciais antes da publicação da semente. As correções ocorreram depois da revelação. Os vetores agora são públicos e devem servir somente para regressão.

O mesmo assistente preparou as tarefas, o oráculo e as soluções. A separação temporal preserva o histórico, mas não garante independência de autoria. Uma avaliação externa exige outro autor ou avaliador, novos casos mantidos fora do repositório até o congelamento e revisão da abstenção. Não houve medição de tokens de inferência.

## Reprodução

Com o histórico completo, Python 3.12, dependências de desenvolvimento e Rust, execute da raiz.

```sh
cargo build --release --locked --manifest-path ailig/validator-rs/Cargo.toml --target-dir ailig/validator-rs/target --bin ailig
python -m tools.maintenance.replay
```
