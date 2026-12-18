# Etapa 1B · Compressão e descompressão incremental

O [compressor](encode.ailig) e o [descompressor](decode.ailig) processam símbolos entre 0 e 15. Cada byte codificado guarda a contagem de 1 a 15 nos quatro bits superiores e o símbolo nos quatro inferiores. Uma sequência superior a 15 continua em outro pacote. Repetir o símbolo em pacotes consecutivos só é canônico quando o anterior já contém 15 ocorrências.

O [adaptador](../../tools/stream/replay.py) em Python alimenta as funções AILIG, conserva o estado entre blocos e desempacota os resultados. O tamanho original é informado pelo chamador. Ele permite detectar truncamento e limitar a expansão. O formato não detecta todas as alterações que preservam o tamanho. A saída parcial pode já ter sido entregue quando um erro é detectado.

## Contratos

- A codificação recebe o pacote pendente (zero no início) e um símbolo. O valor 16 encerra o fluxo. O byte baixo do retorno é o novo estado e o byte alto é o pacote emitido, ou zero quando não há emissão. O retorno 65536 indica erro.
- A decodificação recebe o pacote anterior (zero no início), a quantidade de símbolos restantes e o próximo pacote. O valor 256 encerra o fluxo. O retorno 0 confirma o fim, e 1 indica erro. Para dados válidos, os quatro bits superiores do u64 dão a contagem. Os 60 bits inferiores contêm os símbolos expandidos em grupos de quatro bits.
- Os comandos de encerramento são externos ao fluxo. Um byte zero recebido como pacote é inválido. O adaptador emite o comando final somente ao esgotar a entrada.

## Validação

O commit `be9aaa2` fixou o [oráculo](../../tools/stream/oracle.py) e o [compromisso](commitment.txt). O commit `75caf47` fixou as implementações antes da publicação da [semente](seed.txt). A reprodução exige esse histórico. A semente já é pública e serve para regressão.

O [relatório](report.json) registra 33 fluxos de até 64 símbolos. São 66 testes de ida e volta com blocos de um e sete elementos, todos os 240 pacotes válidos, 22 fluxos malformados e sete chamadas com argumentos inválidos. O piloto original foi comparado nos oito casos com tamanho compatível. O teste compara artefatos, resultados e recibos dos dois executores. Os programas em [C](../../tools/stream/control.c) e [Rust](../../tools/stream/control.rs) verificam os bytes e as classes de erro dos fluxos malformados.

Em Linux, execute da raiz de um clone completo com as dependências de desenvolvimento, Python 3.12, compilador C e Rust.

```sh
cargo build --release --locked --manifest-path ailig/validator-rs/Cargo.toml --target-dir ailig/validator-rs/target --bin ailig
python -m tools.stream.replay
```
