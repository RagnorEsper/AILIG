# AILIG-G Functions 0.2

Status: bootstrap executável inicial, ainda não promovido a linguagem estável.

Esta extensão torna argumentos de runtime acessíveis à sintaxe humana sem criar
uma representação intermediária nova. A fonte é analisada para
`SemanticFunctionModule` e emitida como interface e corpos CIR 0.2.

```ailig
ailig 0.2
module examples.calculator-add
profile pure
export fn main(left:i64, right:i64) -> i64
  let answer:i64 = arith.add left right
  return answer
end
```

- Um módulo contém uma ou mais funções em ordem lexical, com ao menos uma exportada.
- Parâmetros são `i32`, `i64` ou `bool`, únicos e em ordem lexical canônica.
- Resultado e retorno devem ter o mesmo tipo.
- `let` aceita literais e o núcleo puro do AILIG-G 0.1.
- Overflow continua verificado pelo executor CIR 0.2.
- A função pode ser executada com argumentos diferentes sem recompilar.
- `let value:type = call function arguments...` emite `call.pure`; assinatura,
  aridade, tipos e grafo acíclico são validados antes da CIR.

O source map funcional 0.2 liga bytes da fonte, módulo, corpos, operações e spans
por hashes canônicos. Frontends independentes Python e Rust já analisam a fonte
diretamente e produzem a mesma interface e os mesmos corpos CIR nos exemplos
oficiais e em uma campanha seeded de 64 fontes válidas. Os próximos incrementos
incluem um corpus de 17 classes inválidas com diagnóstico e span idênticos. O
source map também é produzido diretamente em Rust e coincide integralmente nos
mesmos 64 casos, incluindo o hash dos bytes UTF-8.

A API transacional `ailig.g-function-transaction/0.2` recebe fonte, nome de origem,
entrypoint e argumentos. Ela preserva o source map, módulo ligado, requisitos,
limites mínimos e outcome em um documento `read_only` com identidade canônica.
Python e Rust produzem e validam a mesma transação. O schema formal fecha os membros;
validadores recalculam vínculos, requisitos, limites e identidades. Outcomes de
argumentos inválidos e overflow permanecem hash-bound e equivalentes. O próximo
incremento já promove o artefato ao registro Python e `ArtifactKind` Rust. Falhas
construtivas usam `ailig.g-function-transaction-error/0.2`: fase, código, mensagem,
diagnóstico opcional e hash canônico. Python/Rust concordam para parsing e entrypoint
ausente. `ailig.g-function-transaction-result/0.2` torna a API total para falhas de
domínio: exatamente um entre `transaction` e `error`, com hash próprio. Campanha
seeded 48/48 inclui sucesso, construção falha e outcome falho com paridade integral.

Para consumidores, `run_g_function_values_0_2` aceita apenas uma lista JSON de
valores escalares na ordem declarada. O frontend deriva da assinatura os nomes e
hashes de tipo exigidos pela transação e devolve o mesmo resultado total. A CLI
Rust equivalente é:

```text
ailig-validator run-g-function-values-0.2 SOURCE ENTRYPOINT "[20,22]"
```

O argumento final pode ser um array JSON inline ou o caminho de um arquivo JSON.
O comando irmão `eval-g-function-values-0.2` emite uma projeção não normativa e
concisa para interação. Ela preserva `result_sha256` e `transaction_sha256`; o
comando `run` continua sendo a fonte da evidência normativa completa.
`check-g-functions-0.2 SOURCE` executa parsing e validação sem execução. Em sucesso,
lista módulo, perfil, quantidade de funções, exports e hashes canônicos; em falha,
retorna `ailig.diagnostic/0.1` e código de processo 2.

A interface pública inicial oculta os nomes internos versionados:

```text
ailig check SOURCE
ailig run SOURCE "[20,22]"
ailig new PROJECT
```

`run` seleciona o entrypoint convencional `main`; as operações longas continuam
disponíveis como interface explícita de conformidade do bootstrap 0.2.
Um projeto 0.1 contém `ailig-project.json` e uma entrada relativa segura. O gerador
inicial cria `src/main.ailig`, recusa sobrescrita e produz um programa que retorna 42.

Aridade incorreta e valor incompatível não escapam como exceção do host: são
registrados como outcome falho e verificável dentro da transação. Erros de parsing
ou entrypoint continuam no ramo `error` do resultado total. A suíte de conformidade
congela hashes para cinco vetores: soma válida, overflow, argumento ausente, tipo
inválido e argumento excedente.
