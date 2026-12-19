# Etapa 1B · Controle de manutenção acumulada

O [programa final](alu.ailig) implementa uma unidade aritmética e lógica de 263 linhas em um módulo AILIG 0.3. O código de operação é o índice da largura (8, 16, 32 ou 64 bits) multiplicado por 25 mais o índice na [lista de operações](../../tools/chain/oracle.py). O resultado é truncado à largura selecionada. Códigos ainda indisponíveis devolvem 2⁶⁴ − 1.

## Procedimento

1. O commit `b926979` fixou o oráculo e o [hash dos vetores](commitment.txt). O commit `1cd07ed` fixou o gerador e o programa final antes da publicação da [semente](seed.txt). A reprodução depende desses commits no histórico completo. Preservar os dois ao integrar.
2. O [reprodutor](../../tools/chain/replay.py) calcula a diferença entre versões especificadas, exige o hash do estado anterior e aplica a edição sobre a última versão aceita. Python e Rust devem concordar na compilação, no artefato e no resultado completo de cada execução.
3. Cada versão recebe três casos para o novo código, um sorteio entre os códigos disponíveis e o primeiro código indisponível. O [histórico](history.csv) guarda hashes da fonte, do artefato e das evidências dos cinco casos por versão.
4. Após 500 casos, a versão final passa por mais 100 verificações, uma por código. A sequência inversa restaura o texto inicial, conferindo cada hash intermediário. A reversão é textual e não recompila as versões intermediárias.

O ensaio local passou nas 100 versões e 100 reversões, com 600 casos comparados entre os dois executores. Os testes negativos cobrem reaplicação, inversão fora de ordem, alteração de contexto, conteúdo ou destino e edição vazia.

## Limites

As primeiras 25 versões introduzem operações. Três versões acrescentam caminhos para novas larguras. Outras 72 apenas ampliam o limite de códigos habilitados. O código 99 devolve a mesma máscara que a sentinela de código inválido. Sua ativação é verificável na fonte, mas o valor retornado sozinho não distingue os dois caminhos.

A sequência mede reprodução e recuperação de edições determinísticas. A semente agora é pública e esteve sob controle do mesmo autor. Para medir manutenção por modelos, usar outro conjunto reservado, com tarefas entre módulos, refatorações e falhas reais. Este ensaio não mede consumo de tokens.

## Reprodução

Em Linux, com o histórico completo, dependências de desenvolvimento e a ferramenta Rust do projeto, execute da raiz do repositório.

```sh
python -m unittest tools.chain.test_chain
cargo build --release --locked --manifest-path ailig/validator-rs/Cargo.toml --target-dir ailig/validator-rs/target --bin ailig
python -m tools.chain.replay
```
