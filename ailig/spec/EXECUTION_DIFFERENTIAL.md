# Conformidade diferencial de execucao AILIG 0.1

## Gate

Os interpretadores Python e Rust executam o mesmo modulo canônico e devem concordar
no documento completo `ailig.execution/0.1`: modulo, hash, entrypoint, tipo, valor,
trace e lista vazia de efeitos. Para erros, ambos devem falhar; o texto diagnostico
nao precisa ser identico durante 0.x.

```powershell
python -m ailig.execution_differential
```

## Campanha inicial

- 40 modulos determinísticos;
- 32 execucoes validas `i32`/`i64`, incluindo zero, negativos e valores proximos aos
  limites;
- 4 overflows esperados;
- 2 grafos ciclicos esperados;
- 2 modulos com efeitos esperadamente recusados.

Resultado inicial em 2026-07-18: 40/40, sem divergencias de decisao ou resultado.

## Limites

Os dois interpretadores ainda compartilham a mesma especificacao e corpus, portanto
concordancia nao prova corretude absoluta. Novas operacoes exigem semantica escrita,
casos de fronteira e expansao desta campanha antes de serem aceitas.
