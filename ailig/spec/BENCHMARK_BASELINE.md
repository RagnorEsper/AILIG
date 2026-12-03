# Benchmark baseline AILIG 0.1

## Objetivo

Detectar regressoes grandes no bootstrap, nao comparar linguagens nem prometer
desempenho de producao. O corpus ainda e pequeno e cabe em cache; resultados mudam
com hardware, energia, antivirus, versao do runtime e carga do sistema.

## Procedimento

```powershell
python -m ailig.benchmark --iterations 100 --warmup 10
```

Cada ciclo relê os 18 JSONs, valida 6 casos positivos, confirma a rejeicao de 12
casos negativos e calcula o hash canonico dos positivos. O relatorio JSON inclui
ambiente, contagens, tempo total, mediana, p95 e throughput.

## Primeira medicao registrada

- Data: 2026-07-18.
- Ambiente: Windows 11 `10.0.26200`, CPython 3.14.3.
- Corpus: 18 artefatos; 100 ciclos medidos e 10 de aquecimento.
- Validacoes: 1.800.
- Throughput observado: aproximadamente 6.685 artefatos/s.
- Ciclo mediano: 2,55 ms; p95: 3,69 ms; maximo observado: 3,85 ms.
- O proximo baseline estabilizado deve usar o corpus de 100 tarefas.

## Politica de regressao

- CI registra o resultado, mas nao falha por tempo enquanto o corpus tiver menos de
  100 tarefas.
- Depois do corpus 100, uma regressao mediana superior a 2x exige investigacao.
- Nenhuma otimizacao pode reduzir verificacoes, evidencias ou comportamento
  fail-closed para melhorar o numero.
- O validador Rust recebera benchmark separado quando a cobertura semantica estiver
  formalmente pareada com o Python.
