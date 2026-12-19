# Etapa 1B · Máquina virtual com saltos e pilha

A [máquina](machine.ailig) é um programa AILIG 0.3. Decodificação, saltos, pilha, aritmética e interrupção por orçamento acontecem em AILIG. A [interface Python](../../tools/stackvm/cli.py) empacota a entrada e compara a saída dos executores Python e Rust.

Cada programa ocupa até oito bytes. O contador começa em zero e indica o índice do byte corrente. A pilha começa vazia e comporta seis valores de oito bits. Os cálculos usam aritmética módulo 256.

| Byte hexadecimal | Efeito |
|---|---|
| 00 | Encerra com sucesso |
| 10 a 1F | Empilha o valor dos quatro bits inferiores |
| 20 | Descarta o topo |
| 30 | Duplica o topo |
| 40, 50, 90 | Substitui os dois valores superiores pela soma, diferença ou produto. Na diferença, subtrai o topo do penúltimo valor |
| 60 a 6F | Salta para o índice indicado pelos quatro bits inferiores |
| 70 a 7F | Valida o destino, retira o topo e salta se o valor era zero |
| 80 | Troca os dois valores superiores |

Os demais bytes são inválidos. O destino do salto condicional é validado mesmo quando o salto não será tomado. Erros preservam o contador e a pilha. Alcançar o fim sem uma instrução de parada gera erro de endereço na próxima tentativa de leitura.

O perfil exige um grafo acíclico. As funções de execução duplicam o número de passos até o limite de 32, sem recursão. O contador virtual permite voltar a instruções anteriores. O orçamento inclui a parada. Após 32 instruções sem encerramento, a máquina devolve o próximo contador e a pilha com estado de orçamento esgotado.

A entrada contém o programa em ordem little-endian e seu tamanho. Os quatro bits superiores da resposta indicam o estado, os quatro seguintes guardam o contador e os 56 inferiores contêm o marcador 1 seguido da pilha, com o topo no byte menos significativo.

## Reprodução

Use um clone completo em Linux com Python 3.12, dependências de desenvolvimento e compiladores C e Rust.

```sh
cargo build --release --locked --manifest-path ailig/validator-rs/Cargo.toml --target-dir ailig/validator-rs/target --bin ailig
python -m tools.stackvm.cli '13 30 76 11 50 61 00'
python -m tools.stackvm.replay
```

O commit `d636d40` fixou o [oráculo](../../tools/stackvm/oracle.py) e o compromisso de 323 programas antes do congelamento da implementação em `a4d0c4d`. A semente agora é pública. Outros 16 programas de contagem regressiva foram acrescentados depois do congelamento. O teste compara estado, contador e pilha com implementações em [C](../../tools/stackvm/control.c) e [Rust](../../tools/stackvm/control.rs).

O [relatório](report.json) inclui todos os 256 valores possíveis do primeiro byte. Os 339 casos produziram 61 paradas normais, 202 instruções inválidas, 14 faltas de operandos, 12 excessos de capacidade, 31 erros de endereço e 19 esgotamentos de orçamento. A distribuição foi escolhida para testar diagnósticos e não representa a frequência de erros em programas de usuários.
