# Fuzzing de propriedades do perfil pure

## Comando

```powershell
python -m ailig.pure_fuzz --seed 0xA11CDB05 --cases 1000
```

O gerador usa PRNG local com seed explícita e cria modulos completos temporarios. Para
cada caso, Python e Rust devem concordar na decisao e, quando valido, no documento
integral `ailig.execution/0.1`.

## Propriedades

- cada literal pertence a faixa declarada `i32` ou `i64`;
- casos validos escolhem operandos cuja soma tambem pertence a faixa;
- casos de overflow usam operandos individualmente validos cuja soma excede a faixa;
- nenhum caso possui capacidades ou efeitos;
- hash, valor, tipo, trace e entrypoint devem ser identicos entre runtimes;
- overflow deve falhar nos dois runtimes, nunca produzir wrap.

## Baseline inicial

- Seed: `0xA11CDB05` (`2703022853`).
- Casos: 1.000.
- Validos: 800.
- Overflows esperados: 200.
- Resultado em 2026-07-18: 1.000/1.000, sem divergencias.

## Limites

Esta campanha e gerativa e reproduzivel, mas nao mede cobertura de codigo e nao usa
instrumentacao coverage-guided. AFL++, libFuzzer/cargo-fuzz, sanitizers e reducao
automatica de casos continuam gates futuros. Uma seed aprovada nao demonstra ausencia
de bugs; ela cria uma regressao permanente e barata.
