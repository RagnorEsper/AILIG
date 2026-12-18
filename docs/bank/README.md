# Etapa 1B · Banco em memória

O [gerador de versões](../../tools/bank/revisions.py) combina o [executor de comandos](../../tools/bench/store.ailig), a [consulta por chave](index.ailig), a condição de escrita e o [limite sobre a soma](quota.ailig). O módulo principal mantém a mesma interface nas cinco versões. Os pacotes mudam de forma independente.

| Versão | Mudança acumulada | Resultados diferentes da anterior em 53 casos |
|---|---|---:|
| 1 | Consulta direta de uma das oito células e aplicação de um lote | — |
| 2 | Verificação do valor anterior antes de escrever | 23 |
| 3 | Máscara na comparação e migração da assinatura de bank.guard | 13 |
| 4 | Rejeição integral de lotes que ultrapassam a soma permitida | 7 |
| 5 | Cancelamento explícito antes da escrita | 4 |

## Contrato

A entrada contém oito inteiros u64 na ordem `batch, cancel, expected, key, mask, mode, quota, state`. O estado guarda oito células de um byte. A chave zero corresponde ao byte menos significativo. O modo 1 devolve a célula ou 256 quando a chave está fora do intervalo. O modo 0 tenta a escrita. Outros modos preservam o estado.

Cada lote executa oito comandos do byte menos significativo ao mais significativo. Os três bits inferiores escolhem a célula. Os cinco superiores representam um valor de 0 a 30 ou o comando 31, que incrementa a célula módulo 256. A condição de escrita verifica uma única célula no estado inicial. O lote pode alterar outras células. A comparação usa o byte inferior do valor esperado e, a partir da versão 3, da máscara. A soma final pode igualar a quota. Um cancelamento diferente de zero na versão 5 ou uma condição recusada devolve o estado anterior.

O ensaio cobre aplicação integral de um lote sobre um estado passado por valor. Não há armazenamento persistente, acesso concorrente ou garantia de isolamento entre clientes. Uma escrita sem alteração e uma rejeição podem devolver o mesmo valor.

## Reprodução

O commit `05555b1` fixou o [oráculo](../../tools/bank/oracle.py) e o [compromisso](commitment.txt). O commit `fae0fd1` fixou as fontes antes da publicação da [semente](seed.txt). Preservar ambos no histórico para a verificação. A semente já é pública e serve para regressão. Uma avaliação independente de modelos precisa de novos casos.

Em Linux com Python 3.12, dependências de desenvolvimento, compilador C e Rust, execute da raiz do clone completo.

```sh
cargo build --release --locked --manifest-path ailig/validator-rs/Cargo.toml --target-dir ailig/validator-rs/target --bin ailig
python -m tools.bank.replay
```

O [reprodutor](../../tools/bank/replay.py) compara os 265 resultados esperados com controles em C e Rust e executa os módulos AILIG nos dois executores. Cada etapa reaproveita os pacotes inalterados. Quatro tentativas de vinculação inválida cobrem pacotes ausentes e assinaturas incompatíveis nas duas direções. Depois, as quatro versões anteriores são recuperadas pelos hashes dos pacotes e seus 212 casos são repetidos. O [histórico](history.json) registra as identidades de cada compilação, resolução e relatório.
