# AILIG-G minima 0.1

AILIG-G e a forma textual humana de autoria. Ela nao e a representacao autoritativa:
o compilador bootstrap produz AILIG-CIR JSON, que passa pelos mesmos validadores e
interpretadores independentes.

## Gramatica inicial

```text
ailig 0.1
module <id>
profile pure
let <id>:<i32|i64|bool> = <literal>
let <id>:<tipo> = <operacao> <argumento>...
return <id>
```

Linhas vazias e comentarios iniciados por `#` sao ignorados. Identificadores sao SSA:
nao podem ser redefinidos nem referenciados antes da declaracao. Ha exatamente um
`return`, que deve ser a ultima instrucao. A versao inicial aceita somente o perfil
`pure` e as operacoes puras do registro 0.1; capacidades, efeitos, blocos, loops,
macros, inferencia e sintaxe livre ainda nao existem.

## Compilacao

```powershell
python -m ailig.g_parser ailig\examples\pure_choice.ailig
```

A saida e CIR validada. O exemplo produz `i64=21` tanto no interpretador Python quanto
no Rust por meio da campanha diferencial. Isso valida o primeiro caminho
`AILIG-G -> AILIG-CIR -> execucao`, mas o compilador ainda e bootstrap Python.

O caminho inverso para o subconjunto representavel produz texto canonico:

```powershell
python -m ailig.g_formatter ailig\corpus\positive\pure_add.module.json
```

Formatar, recompilar e formatar novamente deve produzir os mesmos bytes textuais.
Proveniencia de autoria nao esta presente na forma minima; portanto o round-trip
garante semantica e texto canonico, nao identidade do hash CIR original.

## Campanha gerativa

`python -m ailig.g_fuzz --cases 200` gera programas SSA tipados e reproduziveis,
compila, formata, recompila, verifica idempotencia textual e compara resultados nos
interpretadores Python/Rust. O baseline `0xA11CDB05` passou 200/200 em 2026-07-18.

Mutacao de texto invalido com seed `0xBADA11C` passou 1.000/1.000: 920 fontes foram
recusadas por 13 codigos estruturados, 80 permaneceram validas e nenhuma apresentou
resultado nao deterministico.

## Parser independente

O binario Rust possui `compile-g` e `compile-g-batch`, implementados sem chamar o
parser Python. Na campanha de 200 programas, os dois parsers produziram CIR
estruturalmente identica depois de normalizar apenas `provenance.source`; os dois
interpretadores tambem produziram resultados identicos. A independencia ainda e de
implementacao, nao uma prova formal da gramatica.

Erros sintaticos do parser Rust tambem usam `ailig.diagnostic/0.1`. A campanha
mutacional `0xBADA11C` compara classificacao, codigo, linha e colunas dos dois parsers: em
1.000 fontes houve 920 recusas e 80 fontes ainda validas, sem qualquer divergencia
ou resultado nao deterministico.

O parser reside na biblioteca Rust `ailig_validator`; `compile_g` e o diagnostico
estruturado sao API publica. O binario `ailig-validator` e apenas um adaptador CLI da
mesma implementacao, impedindo drift entre uso embutido e uso por subprocesso.
