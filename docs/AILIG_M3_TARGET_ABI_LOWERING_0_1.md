# AILIG M3 — Alvo, ABI e lowering 0.1

Status: proposta em revisão. O contrato candidato cobre chamadas escalares e compostas, dispatch fechado,
ligação estática e a fronteira verificável de lowering.

Base de implementação: M2 aceito em `221afbdd3e207348b512b63e2c870be394345f1f`.
O [ADR 0008](../ailig/adr/0008-initial-systems-target-and-backend-order.md)
fixa o alvo. [Physical layout 0.4](../ailig/spec/PHYSICAL_LAYOUT_0_4.md)
define a representação dos dados e [Typed memory execution 0.4](../ailig/spec/MEMORY_EXECUTION_0_4.md)
define autoridade e semântica de memória.

## Alvo inicial

O [descritor de alvo 0.1](fixtures/ailig_m3_target_abi_0_1.json) fixa os
campos de configuração usados na fixture de manifesto. `baseline-integer`
usa instruções inteiras x86-64, sem features opcionais, x87, MMX ou SIMD.
A configuração de execução deve garantir a política terminal descrita abaixo.

| Propriedade | Proposta 0.1 |
|---|---|
| Identidade | `x86_64-unknown-none`, perfil `freestanding` |
| Dados | little-endian, ponteiro de 64 bits, alinhamento máximo de 16 bytes para derivação de layout M2 |
| Objeto | ELF64 little-endian, `EM_X86_64`, `ET_REL` |
| Estado usado pela convenção de chamadas | Registradores inteiros, flags e pilha |
| Pilha | 16 bytes de alinhamento antes de CALL, sem red zone |
| Runtime obrigatório | Nenhum. Uma dependência futura precisa de contrato e identificação explícitos. |

O alvo usa a ordem de registradores de argumentos do AMD64 System V para a
fatia inteira. A admissão de assinaturas e a extensão dos valores estreitos
seguem as regras AILIG abaixo. Referência externa:
[AMD64 System V psABI, seção 3.2](https://gitlab.com/x86-psABIs/x86-64-ABI).

A representação de 64 bits não amplia o conjunto de endereços utilizáveis.
Validade de endereço, espaço e provenance continuam obrigações do programa e
do lowering. A representação em memória de uma referência não concede autoridade
para reconstruí-la a partir de um inteiro.

## Chamadas diretas escalares

- A ordem é a ordem semântica do parâmetro na interface CIR validada. Primeiro
  validar nomes e tipos de portas e associá-los à assinatura. O backend não
  reordena argumentos com base na ordem de serialização dos operandos.
- A primeira fatia admite inteiros tipados de 8, 16, 32 e 64 bits, bool e char.
  Unit pode aparecer apenas como retorno, sem valor em registrador. A
  assinatura inteira é verificada antes de emitir qualquer objeto.
- Cada argumento usa uma palavra. Os seis primeiros usam RDI, RSI, RDX, RCX,
  R8 e R9. Os restantes usam slots de 8 bytes na pilha em ordem de argumento.
  O primeiro slot começa em `[rsp+8]` na entrada do callee, após o endereço
  de retorno. Padding para alinhar a área de argumentos vem depois do último
  slot. O caller recupera a área reservada depois do retorno.
- Argumentos e retornos estreitos usam os bits baixos, com os bits restantes
  zerados, inclusive para inteiros com sinal. O callee interpreta o sinal
  conforme o tipo CIR. Bool usa 0 ou 1 e char usa um valor escalar Unicode.
  O retorno escalar usa RAX.
- RBX, RBP, R12–R15 e o valor de RSP no ponto do retorno são preservados pelo
  callee. Os demais GPRs disponíveis são voláteis. DF fica limpo na entrada e
  na saída e o callee não assume valores para as demais flags.
- A área abaixo de RSP só pode ser usada depois de reservada explicitamente.
  A fatia não emite x87, SIMD ou operações dependentes de estado vetorial.
- Rejeitar inteiros de 128 bits, floats, argumentos unit, referências,
  ponteiros, slices, varargs e tail calls na fronteira ABI. As seções abaixo
  definem as formas admitidas de agregados, chamada indireta e ligação.

## Agregados e variantes por cópia

O perfil inicial admite arrays, tuplas, registros e variantes nativos, de
tamanho não nulo, compostos recursivamente de escalares admitidos e unit
interno. A derivação usa target M2 (64 bits, little-endian, alinhamento máximo
16). A representação canônica inclui padding e dados inativos zerados.
Representações packed, layouts vazios e valores com sidecars de autoridade
são recusados na fronteira ABI.

Cada argumento composto é materializado em uma cópia distinta, alinhada e
inicializada pelo caller. Uma palavra com o endereço da cópia ocupa a próxima
posição de argumento, inclusive nas posições da pilha. A cópia pertence ao
caller e permanece legível pela duração da chamada. O callee não pode mudá-la,
retê-la ou usá-la para formar um ponteiro CIR. Se precisar de armazenamento
mutável, cria armazenamento próprio. Identidade e alias do armazenamento
físico não são observáveis como valores da linguagem.

Retorno composto recebe uma palavra oculta inicial que aponta para um slot
distinto e alinhado, de propriedade do caller. Assim, a primeira palavra
explícita passa para RSI. O callee escreve a representação completa antes
de retornar normalmente. RAX fica sem valor semântico nesse caso. Um trap
não entrega valor e o slot não pode ser observado como resultado. Ponteiros
ocultos são detalhes do contrato de chamada e não concedem capabilities.

## Dispatch indireto

A primeira forma de chamada indireta usa o contrato
[`call.table` 0.4](../ailig/spec/INDIRECT_CALL_0_4.md). A tabela fechada contém
1 a 64 alvos locais em ordem canônica, únicos e de assinatura idêntica,
efeitos vazios e ABI AILIG. A validação do CIR verifica todos os alvos,
incluindo custos, limites e ausência de ciclos. A primeira fatia não admite
call.table em programas temporais de memória. A ordem vem do CIR. O índice u32 é testado contra o tamanho antes
de qualquer acesso à tabela. Entrada fora do limite causa falha terminal.
O chamador usa a mesma regra de passagem direta após resolver a entrada.
Endereços numéricos, símbolos externos arbitrários e ponteiros de função
vindos do programa não são destinos admitidos.

Uma tabela em .rodata pode codificar deslocamentos relativos de 32 bits
com sinal em relação ao início da tabela. O linker deve validar que cada
deslocamento cabe nessa largura e resolve para a entrada de função declarada.
Quando a tabela contém uma entrada que não começa na mesma posição que a
base, o addend precisa compensar a diferença entre o campo e a base da tabela.

## Símbolos, ligação e interoperabilidade

Objetos da fatia usam .text executável somente leitura e .rodata somente
leitura. Objetos podem declarar funções internas ou interfaces explícitas
para ligação estática. Um mapa de símbolos vincula cada interface a um nome
externo, hash de assinatura semanticamente completa e identidade deste contrato.
A ligação recusa definições duplicadas, símbolos indefinidos ou incompatíveis,
resolução implícita e dependências dinâmicas. Referências a símbolos internos
são locais. Interfaces entre objetos são fortes e têm visibilidade hidden.
Helpers exigem interface explícita e verificação igual à dos demais símbolos.

A fatia admite relocações RELA R_X86_64_PC32 em campos de 4 bytes, com
deslocamento S + A - P interpretado como inteiro de 32 bits com sinal. S é o
endereço do símbolo, A o addend explícito e P o endereço do campo. Os campos
devem caber na seção, não se sobrepor e apontar para o símbolo e uso previstos
no plano de lowering. Sem GOT, PLT ou símbolos dinâmicos. A ligação valida
esta lista fechada antes de produzir imagem. Posição das seções e entrada de
boot pertencem à configuração da imagem futura. O objeto não fornece startup.
Interop aceita apenas adaptadores com assinatura, layout e política de falha
declarados, sujeitos à mesma verificação. Nenhum ABI de C é inferido do triple.

## Fronteira CIR → backend

A unidade de entrada é um programa CIR validado para freestanding. A primeira
verificação fecha o grafo de chamadas, confirma assinaturas e layouts e exige
que cada opcode possua uma regra de lowering identificada no plano. A resolução
de chamadas e efeitos precede a emissão. Se faltar uma regra, o plano é
recusado antes de publicar objeto.

O manifesto proposto `ailig.m3-lowering/0.1` contém exatamente `schema`,
`target`, `profile`, `stage` e `inputs`. Target e profile são os valores
deste contrato. Stage é `planned` ou `emitted`. Inputs é um objeto com
`cir`, `target_abi`, `toolchain`, `lowering_plan` e `source_map`.
Cada entrada é SHA-256 em hexadecimal minúsculo dos bytes do artefato
entregue ao verificador. Source map pode ser null quando ausente. Para
`emitted`, exige-se ainda o membro superior `object_sha256`, com hash dos
bytes ELF. Stage planned não recebe esse membro.

A identidade do manifesto é SHA-256 do UTF-8 de JSON compacto, sem BOM ou
newline final e com chaves ordenadas lexicograficamente. O envelope contém
apenas chaves e valores ASCII dos conjuntos definidos, hashes e null.
O verificador rejeita membros duplicados, extras, ausentes, hash divergente,
stage incompatível e serialização divergente. Depois verifica o conteúdo dos
artefatos. O descritor de toolchain declara versões e identidades dos binários
e a configuração efetiva do backend e linker, inclusive features de CPU. O
plano registra identidade do módulo, regras por função/opcode, interfaces,
layout, locais de trap e relocações esperadas. Cada local preserva identidade
da função, posição CIR e localização de origem quando houver mapa. Validar
os hashes prova integridade dos inputs. Validar a tradução exige verificação
semântica do plano e evidências independentes sobre a saída.

Overflow checked falha na operação correspondente. Wrapping e saturating
preservam a largura e política da operação CIR. Um trap de origem ou uma
violação semântica detectada é terminal e não produz valor. Panic com
recuperação ou unwind é recusado na fatia. Para um abort admitido, o backend
pode emitir UD2 numa fronteira cuja configuração de execução trate a exceção
como terminal e vincule o local à causa no plano. Sem essa configuração, a
regra não está disponível. Não há fallback a libc, WASI ou helper implícito.

## Fixture escalar independente

[`ailig_m3_scalar_call.s`](fixtures/ailig_m3_scalar_call.s) é um oráculo de
convenção de chamadas escrito à mão. Depois de reservar a área de argumentos,
o caller passa seis escalares em registradores e o sétimo na pilha. O terceiro
é `i8(-1)`, transportado como 255. O callee confirma RSP, verifica as sete
posições, interpreta o sinal e devolve `u16(24)`. O caller confere o resultado
e os registradores não voláteis.

Em host Linux x86-64, a fixture pode ser executada com GNU Binutils:

```sh
as --64 docs/fixtures/ailig_m3_scalar_call.s -o /tmp/ailig_m3_scalar_call.o
readelf -h -r /tmp/ailig_m3_scalar_call.o
ld -o /tmp/ailig_m3_scalar_call /tmp/ailig_m3_scalar_call.o
/tmp/ailig_m3_scalar_call
```

O objeto deve ser ELF64, little-endian, AMD64 e relocável. O programa deve
sair com código 0. O syscall Linux está apenas no invólucro de teste que
comunica o resultado ao host. A subrotina exercitada não depende desse syscall.
Trocar 255 por -1 no transporte em RDX ou reservar 24 bytes em vez de 16
faz a fixture sair com código 1.

## Fixture de agregados, dispatch e relocação

[`ailig_m3_aggregate_call.s`](fixtures/ailig_m3_aggregate_call.s) exercita
um registro com padding interno e final, retorno `option<u64>` por slot
oculto, tabela relativa e rejeição de índice fora dos limites. A fixture
observa códigos internos para conferir as rejeições; a interface de produção
usa falhas terminais. O wrapper de teste segue a convenção Linux apenas para
reportar o resultado ao host.

Execute [`check_ailig_m3_abi.sh`](fixtures/check_ailig_m3_abi.sh) em Linux
x86-64 com GNU Binutils para montar e executar as duas fixtures e verificar
os cabeçalhos e a lista de relocações dos objetos. O script também confirma
que o linker rejeita símbolos indefinidos e múltiplas definições. A fixture
composta combina mecanismos da ABI para testá-los no nível de máquina. Isso
não amplia o conjunto de tipos ou programas admitidos por call.table no CIR.

## Verificador do manifesto

[`check_ailig_m3_manifest.py`](fixtures/check_ailig_m3_manifest.py) valida a
forma canônica do envelope e confere os hashes dos arquivos passados por
`--cir`, `--target-abi`, `--toolchain` e `--lowering-plan`. `--source-map` é
usado quando declarado e `--object` somente em stage emitted. O programa
imprime a identidade do manifesto após todas as verificações de integridade.
Requer Python 3.11 ou posterior.

## Verificação do plano e da ligação

O oráculo [check_ailig_m3_plan.py](fixtures/check_ailig_m3_plan.py) compara
uma projeção de sites CIR ordenados às regras do plano. Os nomes de opcode
do oráculo são rótulos da fixture. O adaptador `check_linked_cir` valida o artefato linked-module/0.3 e
extrai sites e operações do CIR produzido pelo compilador existente. A versão de fixture distingue soma checked,
wrapping e saturating, preserva sites de chamada e exige configuração
terminal para checked, abort e índices fora dos limites em call.table. Os
testes compilam uma tabela fechada no perfil freestanding e rejeitam mudanças
na ordem dos alvos no plano. O oráculo também confere identidade de assinatura
entre as declarações de importação e exportação, sob uma identidade de ABI
fixa. O hash semântico deve vir do front-end confiável.

```sh
sh docs/fixtures/check_ailig_m3_abi.sh
python docs/fixtures/test_ailig_m3_plan.py -v
PYTHONPATH=. python docs/fixtures/test_ailig_m3_cir.py -v
```

O teste de relocação liga um objeto com referência PC32 dentro do alcance e
exige rejeição ao deslocar a seção de destino para fora dele. O teste de
assinatura usa o mesmo nome de símbolo para tipos inteiros com e sem sinal
e exige rejeição apesar da largura de máquina coincidir.

O workflow [AILIG M3 contract](../.github/workflows/ailig-m3-contract.yml)
executa as fixtures de ABI e os testes de plano no SHA do PR. A execução
pode ser reproduzida com os comandos acima em Linux x86-64.

## Evidência para aceite M3

As fixtures cobrem a ABI proposta e a correspondência entre as regras do
plano e uma fatia de CIR real effect-free, de bloco único com retorno.
A fixture é compilada pelo front-end de perfis AILIG-G 0.4 como
`freestanding`, e o oráculo recusa CIR de outro perfil. Quando há mapa de
origem, o oráculo revalida o mapa contra a fonte e exige a identidade do
mesmo módulo vinculado. A fixture de manifesto planned confere os hashes
dos bytes do CIR, do plano e do mapa validado. A fixture inclui o descritor de alvo e ABI 0.1 versionado. O descritor
de toolchain permanece ilustrativo, pois o backend ainda não foi escolhido.
O registro de operação do plano inclui tipos, operandos e destino de chamada do CIR.
A revisão formal do contrato ainda está pendente. Esta evidência não valida
uma saída gerada por backend. As fixtures de máquina são assembly escrito à mão.
