# Coverage-guided fuzzing da AILIG

## Escopo

O alvo `ailig_json` entrega bytes arbitrarios ao parser JSON e, quando encontra um
documento reconhecivel, percorre a canonicalizacao, o validador correspondente e o
interpretador de modulos `pure` validos. O objetivo e encontrar crashes, panics,
comportamento indefinido e caminhos inesperados; uma campanha curta sem falhas nao e
prova de correcao.

O `cargo-fuzz` usa libFuzzer e AddressSanitizer por padrao. Como essa combinacao nao e
suportada no target Windows MSVC, a campanha oficial e executada no WSL2 Ubuntu com
Rust nightly. Os artefatos, binarios e mutacoes descobertas permanecem locais; apenas
os tres seeds legiveis sao versionados.

## Reproducao

Pre-requisitos no WSL: `g++`, `rustup`, toolchain `nightly` e `cargo-fuzz`.

```bash
source "$HOME/.cargo/env"
cd /mnt/e/CDBOS/ailig/validator-rs
bash fuzz/run_smoke.sh 60
```

Crashes reproduziveis, se encontrados, ficam em `fuzz/artifacts/ailig_json/` e devem
ser convertidos em testes de regressao antes da correcao.

## Baseline de 2026-07-18

- Ferramenta: `cargo-fuzz 0.13.2`, libFuzzer com AddressSanitizer.
- Duracao configurada: 45 segundos; 46 segundos efetivos.
- Execucoes: 139.156 (media 3.025/s).
- Cobertura final: 1.917 counters; 5.672 features.
- Corpus final local: 787 unidades, 119 KiB.
- Pico de memoria: 424 MiB.
- Resultado: nenhum crash, panic, timeout de unidade ou diagnostico do sanitizador.

Este baseline libera o proximo incremento de operacoes puras, mas campanhas maiores,
outros sanitizers, corpus de 100 tarefas e testes diferenciais continuam obrigatorios.

## Revalidacao apos `arith.sub` e `arith.mul`

Campanha de 15 segundos (17 efetivos) com seed estrutural das novas operacoes executou
98.779 entradas, atingiu 1.967 counters/6.390 features e terminou sem falha ou
diagnostico do AddressSanitizer.

## Revalidacao apos booleanos e comparacoes

Campanha de 10 segundos (11 efetivos), com seed `cmp.lt` retornando `bool`, executou
61.102 entradas, atingiu 2.037 counters/6.547 features e terminou sem falha ou
diagnostico do AddressSanitizer.

## Revalidacao apos `value.select`

Campanha de 10 segundos (11 efetivos), com seed de selecao tipada, executou 39.146
entradas, atingiu 2.110 counters/6.742 features e terminou sem falha ou diagnostico
do AddressSanitizer.
