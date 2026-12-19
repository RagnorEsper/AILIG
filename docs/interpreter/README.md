# Etapa 1B · Interpretador de atribuições

O [interpretador](assign.ailig) é um programa de teste escrito em AILIG 0.3. A gramática abaixo pertence ao programa. A sintaxe de AILIG permanece inalterada.

Cada linha atribui a uma das variáveis `a`, `b`, `c` ou `d` um operando ou uma expressão binária. Um operando é uma variável ou um dígito decimal. Os operadores são `+`, `-`, `*` e `/`, com divisão inteira. Valores armazenados variam de 0 a 4095. Não há espaços, parênteses ou múltiplos operadores na mesma instrução.

A [interface de terminal](../../tools/interpreter/cli.py) lê a entrada padrão e apresenta um objeto JSON por linha. O programa AILIG analisa a instrução, consulta as variáveis e decide se a alteração deve ser aplicada. O adaptador transporta o estado entre instruções, compara os dois executores e mostra as variáveis definidas. O estado é descartado ao encerrar a sessão.

Em Linux com Python 3.12, dependências de desenvolvimento, compiladores C e Rust e histórico completo, execute a partir da raiz.

```sh
cargo build --release --locked --manifest-path ailig/validator-rs/Cargo.toml --target-dir ailig/validator-rs/target --bin ailig
printf 'a=8\nb=a*a\nc=b/0\nd=b+a\n' | python -m tools.interpreter.cli
python -m tools.interpreter.replay
```

## Estado e diagnósticos

A função principal recebe o tamanho em bytes, o estado anterior e até oito bytes de texto em ordem little-endian. Apenas tamanhos 3 e 5 são válidos. Os 48 bits inferiores guardam quatro campos de 12 bits. Os bits 48 a 51 distinguem variáveis definidas de posições vazias. O byte superior do retorno informa o diagnóstico. Apenas os 52 bits inferiores são reenviados.

| Código | Resultado | Casos |
|---|---|---:|
| 0 | Atribuição concluída | 125 |
| 1 | Sintaxe inválida | 7 |
| 2 | Variável sem valor | 19 |
| 3 | Divisão por zero | 6 |
| 4 | Resultado negativo ou superior a 4095 | 17 |

Os erros têm prioridade na ordem da tabela e preservam todas as variáveis. O [relatório](report.json) registra 174 instruções em 13 programas, com 33 transições diretas de erro para sucesso. O teste verifica o estado completo e o diagnóstico depois de cada linha com um [oráculo Python](../../tools/interpreter/oracle.py) e controles em [C](../../tools/interpreter/control.c) e [Rust](../../tools/interpreter/control.rs).

O commit `a910042` fixou o oráculo e o compromisso dos casos. O commit `d7de651` fixou o interpretador antes da publicação da semente. Preserve ambos para a reprodução histórica. O conjunto é público e serve para regressão.
