# AILIG Flow 0.5 · biblioteca experimental do M7

O dialeto textual tem execução em Python e [compilação e replay Rust](AILIG_M7_VERIFIED_FLOW_0_5.md). A sintaxe é separada dos
módulos de memória e dos kernels de efeito. O recibo identifica
o programa compilado, incluindo os artefatos vinculados. Alterações em
comentários ou espaços preservam a identidade.

Na raiz do pacote Linux instalado, execute

```sh
python -m ailig.g_flow_0_5 check examples/m7_base.flow
python -m ailig.g_flow_0_5 run examples/m7_base.flow
python -m ailig.hosted_flow_0_4
```

O primeiro comando emite o programa validado. O segundo retorna 42.
O terceiro compila os dois exemplos, executa os provedores em uma área de
teste e confere quatro reservas. No checkout use o prefixo `ailig/examples`
nos dois primeiros comandos. Os exemplos estão em
[m7_base.flow](../examples/m7_base.flow) e [m7_hosted.flow](../examples/m7_hosted.flow).

## Programa

Fonte ASCII de até 65536 bytes com uma instrução por linha e comentários
iniciados por #. A primeira linha útil é `ailig flow 0.5`, seguida por
`profile NOME`, importações opcionais e funções `fn NOME` terminadas por
`end`. A entrada é main. As funções compartilham o acumulador u64 inicialmente
zero, uma coleção vazia e uma arena inicialmente ausente. Cada execução
começa com estado novo. Operandos são decimais sem sinal ou zeros à esquerda.

| Disponibilidade | Instruções e semântica |
|---|---|
| Todos | const N substitui o acumulador. add, sub, mul, min e max recebem N. A aritmética rejeita estouro |
| Todos | push copia o acumulador. pop remove e devolve o último elemento. get N lê pelo índice zero-based. sum e length retornam soma verificada e tamanho. clear esvazia. Limite de 256 u64 |
| Todos | call NOME, repeat N seguido por bloco e end, if_eq N seguido por bloco, else, bloco e end |
| hosted, systems, freestanding | alloc N cria uma arena local zerada de 1 a 4096 bytes. free descarta a arena. fill N preenche com byte N |
| hosted, systems, freestanding | store_le N e store_be N serializam o acumulador em oito bytes a partir do deslocamento N. load_le N e load_be N decodificam. byte N lê um byte. Alinhamento livre e limites verificados |
| hosted | import NOME TIPO declara clock, read, create, process ou network. effect NOME invoca o kernel vinculado |

Operações sem resultado preservam o acumulador. Os limites de expansão,
blocos, chamadas e diário seguem o [contrato hosted](AILIG_M7_HOSTED_FLOW_0_4.md).
Uma falha de biblioteca encerra o fluxo com status base_error, operação e
código overflow, bounds, unallocated, already_allocated, empty ou capacity.
Efeitos anteriores permanecem registrados. A CLI retorna 1 em caso de erro.

## Vinculação pelo host

```python
from ailig import g_flow_0_5 as source
from ailig.hosted_flow_0_4 import Journal, replay

def execute(text, bindings, providers, db, session):
    program = source.compile(text, bindings)
    result = Journal(db, quota=100).execute(program, providers, session)
    return replay(program, result)
```

O host fornece bindings por nome com kind, artifact e arguments. A compilação
confere tipo e artefato em todos os caminhos. Os provedores ficam separados.
A CLI Python sem vínculos aceita apenas programas sem importações. A arena é uma
simulação local, sem ponteiros externos, alocador global ou emissão nativa.
O formato anterior 0.4 mantém suas operações e recibos originais.

Consulte os [provedores de processo e rede](AILIG_M7_RESOURCES_0_5.md) para os contratos de posse e cancelamento.
