# Piloto comparativo da AILIG

Este piloto verifica se as quatro implementações produzem o mesmo resultado e mede o custo de executar cada uma como processo novo em Linux x86-64. Os programas trabalham com entradas de tamanho fixo. O protocolo separa a execução dos programas, os controles de manutenção e a avaliação futura de modelos.

## Referência e cobertura

A referência de linguagem é [315ee5f](https://github.com/RagnorEsper/AILIG/commit/315ee5f8419def6955243b60da9113c21cc3437d), árvore Git `893ea5d61197f60bed4bf769e621c3db22f37df7` de `ailig/`. O [registro das verificações](reference.json) identifica as execuções da revisão. Os resultados de migração e distribuição do M9 pertencem aos pacotes anteriores.

| Tarefa | Contrato por palavra de oito bytes |
|---|---|
| [Interpretador](../../tools/bench/expr.ailig) | Lê três números decimais de dois dígitos separados por adição, subtração ou multiplicação. Soma o estado inicial ao primeiro número e avalia da esquerda para a direita |
| [Compressão RLE](../../tools/bench/rle.ailig) | Agrupa símbolos entre 0 e 15. Cada byte de saída contém o comprimento nos quatro bits altos e o símbolo nos baixos. A primeira sequência fica na posição mais significativa |
| [Banco em memória](../../tools/bench/store.ailig) | Atualiza oito células de um byte. Os três bits baixos selecionam a chave. Os cinco altos escrevem um valor, com zero para apagar e 31 para incrementar módulo 256 |
| [Máquina virtual](../../tools/bench/vm.ailig) | Executa oito instruções sobre um acumulador. Os dois bits baixos selecionam adição, XOR, multiplicação ou subtração. Os seis altos fornecem o operando |

Cada tarefa tem 16 vetores escalares e dois lotes com 16 e 128 palavras, totalizando 72 casos. O [oráculo](../../tools/bench/corpus.py) calcula os valores esperados. A ordem dos bytes é little-endian. Os lotes repetem os 16 vetores na mesma ordem e começam com estado zero. Cada saída alimenta o próximo bloco, exceto na compressão, que reinicia por bloco. A soma de controle acumula `s = (257 * s + resultado) mod 2^64`. O oráculo e os programas usam aritmética modular de 64 bits.

As quatro implementações precisam passar nos 72 casos antes de medir tempo. A reprodução usa o mesmo SHA da árvore de linguagem e recusa edições locais em `ailig/`. A comparação cobre o perfil puro e casos válidos. Não estabelece equivalência para toda entrada, banco persistente, compressão de arquivos arbitrários ou desempenho em produção.

## Resultados locais de 18/12/2026

Os 288 resultados coincidiram com os valores esperados. O [relatório bruto](pilot-linux.json) contém os 72 casos, as versões, os hashes de fontes e binários e 336 amostras medidas. A tabela apresenta a mediana do tempo de parede em milissegundos para lotes de 128 palavras. Cada célula resume sete execuções de processo completo.

| Tarefa | AILIG | Python | Rust | C |
|---|---:|---:|---:|---:|
| Expressões | 118,323 | 8,283 | 1,021 | 0,919 |
| Compressão RLE | 157,497 | 9,238 | 0,899 | 0,706 |
| Banco em memória | 251,563 | 8,732 | 1,063 | 0,765 |
| Máquina virtual | 170,071 | 8,180 | 1,121 | 0,860 |

O banco em memória teve o maior tempo mediano da AILIG no lote de 128 palavras e o maior pico de RSS, 69.904 KiB. O próximo diagnóstico deve medir separadamente a leitura e validação do artefato, a execução e a geração de recibos. O piloto atual não determina qual etapa explica o custo.

Os 100 inversos conhecidos restauraram o estado original. Somados os casos, foram 190.964 bytes de fonte, 2.390.739 de CIR ligado e 121.244 de projeção. A avaliação com modelos e a coleta de uso de tokens permanecem pendentes.

## Como reproduzir

Use um clone com o histórico da referência em Linux x86-64, Python 3.12 com `ailig/requirements-dev.txt`, Rust 1.99.0, Cargo e um compilador C17. Execute na raiz do repositório.

```sh
python -m unittest tools.bench.test_pilot tools.bench.test_trials
python -m tools.bench.pilot --samples 7 --output pilot.json
python -m tools.bench.maintenance --output changes.json
python -m tools.bench.verify pilot.json changes.json
python -m tools.bench.verify docs/benchmarks/pilot-linux.json tools/bench/changes.json
```

Omitir `--samples` executa apenas a conformidade. A CI repete os controles e valida o relatório arquivado sem exigir os mesmos tempos. A comparação usa AILIG via `ailig exec` com artefato estruturado e binário Rust em perfil release, Python com `-I -S`, Rust com `-O` e C com `-O2`. A geração dos artefatos e a compilação ocorrem antes da medição. AILIG expande os lotes em chamadas e acessos a elementos do array. Os outros programas iteram sobre os argumentos.

O [medidor Linux](../../ailig/packaging/measure_linux.c) usa relógio monotônico e `wait4`. Para cada tarefa e tamanho descarta uma execução de aquecimento e alterna a ordem das linguagens nas repetições. O relatório preserva as amostras de tempo de parede, CPU e pico de RSS. Ausência de RSS útil é registrada como `null`. Cada repetição inclui criação de processo, leitura dos argumentos e saída. Em AILIG inclui ainda leitura e validação do artefato e emissão das identidades da execução. As medições não isolam o tempo do algoritmo e não sustentam um ranking geral das linguagens.

## Manutenção e avaliação de modelos

Os [100 controles](../../tools/bench/changes.json) usam 25 alterações independentes por programa. Cada alteração de uma operação gera uma divergência observada no executor de referência. Só entram no conjunto mutações detectáveis por pelo menos um vetor. A aplicação do inverso conhecido precisa restaurar o snapshot inteiro e o resultado. Os tamanhos em bytes descrevem representações com quantidades diferentes de contexto. A projeção revela uma operação cuja localização já é conhecida. O total de bytes não estima tokens.

Para gerar o material de avaliação offline, execute

```sh
python -m tools.bench.trials tools/bench/changes.json --export prompts.jsonl
```

Cada linha traz `prompt_sha256` e `prompt`. Para cada alteração há uma solicitação por representação, com fonte completa, CIR ligado ou projeção de um nó. As três compartilham especificação, local e um exemplo com falha. Use apenas o campo `prompt` em cada sessão independente, sem expor o repositório, o inverso ou os outros vetores. As 300 solicitações são públicas e servem como piloto de reparo localizado. Uma avaliação cega exige um corpus reservado.

O avaliador recebe um JSON com `schema` igual a `ailig.repair-trials/0.1`, `model` e `tokenizer` com versões fixadas e uma lista `records` de 300 respostas. Cada registro deve conter exatamente os campos abaixo.

| Campos | Conteúdo |
|---|---|
| `prompt_sha256` | Identidade exportada |
| `session_sha256`, `response_sha256` | SHA-256 em hexadecimal minúsculo do identificador da sessão e do registro integral de resposta, ambos exclusivos |
| `statement` | Uma instrução let sem recuo, ou `null` para abstenção |
| `input_tokens`, `output_tokens`, `reasoning_tokens`, `elapsed_ms` | Inteiros não negativos informados pela execução ou `null` quando indisponíveis |

```sh
python -m tools.bench.trials tools/bench/changes.json --score respostas.json > resultados.json
```

O avaliador aplica uma tentativa por solicitação no escopo do nó autorizado e verifica o exemplo e os outros 15 casos do programa. Distingue abstenção, rejeição, erro no exemplo, erro nos demais casos e sucesso. Conta regressões por caso que passava antes. Cada métrica registra a cobertura e omite o total se faltar qualquer observação. Tokens de raciocínio podem já integrar a saída e ficam separados. As identidades detectam reuso declarado. O avaliador não autentica o provedor nem certifica o isolamento das sessões. Preserve as respostas originais para auditoria, sem publicar dados privados.

O piloto não chama serviços de IA. Os controles sintéticos exercitam a avaliação e não constituem resultados de modelos.
