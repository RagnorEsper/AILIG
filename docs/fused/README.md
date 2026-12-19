# 1B · Manutenção cumulativa de instruções compostas

A versão final contém 1.048 linhas AILIG, dez módulos de cálculo e um despachante com 521 operações no conjunto vinculado. O código decimal de 00 a 99 escolhe duas operações. A dezena aplica a primeira a x e y, e a unidade aplica a segunda ao resultado e a z. A ordem é soma, subtração, multiplicação, AND, OR, XOR, NAND, NOR, AND com o segundo operando invertido e OR com o segundo operando invertido. A aritmética usa 64 bits sem sinal com retorno modular.

Cada alteração acrescenta uma ramificação e um cálculo explícito. O ensaio percorre 00, 10, …, 90, 01, …, 99. O retorno para código indisponível é o maior inteiro de 64 bits sem sinal. Um cálculo válido também pode produzir esse valor. O primeiro caso de cada versão foi sorteado para distinguir a nova operação da rejeição anterior.

## Evidências

O commit 6454ed8 fixou o oráculo e o compromisso dos casos antes do gerador. O commit 5624e56 registrou o gerador antes da divulgação da semente. Preservar os commits na integração. A semente esteve sob controle da mesma autoria e hoje é pública. A sequência é determinística e não avalia o desempenho de um modelo em 100 tarefas independentes.

O [histórico](history.csv) contém a revisão, o código, o módulo, o hash das dez fontes de cálculo e o hash da evidência de execução. O despachante é fixo. A aplicação exige o hash do módulo anterior. A reversão exige também o hash do conjunto e restaura a revisão anterior antes de recompilar o módulo.

| Verificação por implementação | Casos |
|---|---:|
| 100 versões, incluindo regressão de todos os códigos anteriores no módulo alterado | 940 |
| Integração final dos 100 códigos e dois códigos inválidos | 102 |
| 100 reversões com rejeição do código removido e regressão dos restantes no módulo | 550 |
| Total | 1.592 |

Python e Rust conferem artefatos e resultados. A integração entre módulos ocorre na versão final. As edições são geradas sobre uma interface fixa, portanto não substituem a avaliação de migrações entre módulos.

## Reprodução

Em uma cópia com histórico completo e as dependências de desenvolvimento instaladas, execute na raiz do projeto. O último comando exporta os onze arquivos para uma pasta nova e aceita versões de 0 a 100.

```sh
python -m unittest tools.fused.test_fused
cargo build --release --locked --manifest-path ailig/validator-rs/Cargo.toml --target-dir ailig/validator-rs/target --bin ailig
python -m tools.fused.replay
python -m tools.fused.export 100 fused100
```

## Migração de interface a partir da revisão 100

O experimento acrescenta uma máscara de saída às dez unidades. Nas etapas 1 a 10,
o despachante acompanha uma unidade por vez e fornece todos os bits ativos,
preservando a interface pública. Para cada troca, o teste exige rejeição por
assinatura incompatível nas duas combinações entre consumidor e unidade de
versões diferentes. A etapa 11 expõe `main(code,mask,x,y,z)` e retorna
`resultado & mask`. Códigos inválidos continuam retornando o máximo de u64,
mesmo com máscara zero.

Cada implementação executa 614 casos na ida e 312 na volta. As etapas 0 e 10
cobrem as 100 operações, as intermediárias amostram uma por unidade e a final
aplica três máscaras a cada operação. Cada etapa inclui dois códigos inválidos.
A reversão confere os fontes, recarrega os artefatos por hash e compara o
relatório de cada versão com o da ida.

Execute `python -m tools.fused.migration` no ambiente do replay para comparar
com o relatório versionado. Use `python -m tools.fused.migration --export 11 saida`
para materializar uma etapa de 0 a 11 em diretório novo. O experimento mede
a compatibilidade de mudanças programadas. Não mede consumo de modelos.
