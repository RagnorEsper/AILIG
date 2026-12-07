# AILIG M4 — Primeira emissão ELF64

A fatia experimental usa o [contrato M3 aceito](AILIG_M3_ACCEPTANCE.json).
O emitter Python valida linked CIR canônico e baixa aritmética `u64`, operações bit a bit, comparações, desvios e chamadas
para instruções inteiras de x86-64. GNU assembler é a
primeira toolchain de emissão. Cada execução exige um SHA-256 explícito do
executável do assembler e registra a versão que realizou a emissão. A
fixture usa GNU ld para verificar ligação e execução no host Linux x86-64.

## Entrada e saída

A entrada é um módulo de perfil freestanding com uma função exportada, um
grafo acíclico de blocos e dois parâmetros u64. Funções internas podem receber
parâmetros u64 e devolver u64. As chamadas `call.pure` passam os
seis primeiros argumentos por RDI, RSI, RDX, RCX, R8 e R9. Os demais usam
slots de oito bytes na pilha em ordem CIR. O caller reserva e recupera a área
de argumentos e mantém alinhamento de 16 bytes antes da chamada. O retorno usa RAX.
Cada função realinha a própria pilha antes de emitir chamadas. As referências
a funções internas são locais ao objeto. O backend admite `jump`, `branch` e retorno `u64`. A cobertura escalar
inclui adição, subtração e multiplicação nos modos checked, wrapping e
saturating, divisão checked, resto, deslocamentos lógicos, operações bit a
bit `and`, `or`, `xor` e `not`, e comparações `eq`, `lt`, `le`, `gt` e
`ge`. Deslocamentos recebem uma contagem `u32` e a largura é verificada antes
da instrução x86-64. Literais `u64`, `u32` e `bool` ocupam slots de oito bytes. Os resultados e parâmetros de cada bloco
ocupam slots distintos. Cada aresta copia seus argumentos para o bloco de
destino antes do salto, na ordem dos parâmetros de destino. As duas entradas ABI chegam em RDI e RSI e o resultado sai em
RAX. O módulo produz um objeto AMD64 ELF64 little-endian `ET_REL`, com símbolo
`ailig_entry` por padrão, global e hidden, sem relocações. O chamador da fixture
fornece o único ponto de entrada de processo e reporta os valores ao teste.

```sh
python -m ailig.backends.x86_64_scalar_0_1 input.cir.json \
  --target-abi docs/fixtures/ailig_m3_target_abi_0_1.json \
  --assembler /usr/bin/as --assembler-sha256 "$AILIG_AS_SHA256" \
  --output program.o
```

`AILIG_AS_SHA256` deve conter o hash da instalação do assembler selecionada.
Após a emissão, stdout contém um registro com hashes do CIR, descritor de
alvo, backend, assembler, assembly e objeto. A publicação do arquivo é
atômica. CIR fora da fatia ou uma identidade incompatível de toolchain
falham antes de publicar a saída. Operações que podem falhar exigem `--terminal-traps`.
Estouro checked, divisor zero, contagem de deslocamento fora da largura e
seletor fora da tabela emitem `UD2` no caminho que encontra a falha.
O registro de emissão
inclui a opção de falha terminal.

## Verificação

```sh
python -m unittest discover -s docs/fixtures -p 'test_ailig_m4_scalar.py' -v
```

A fixture compila fonte AILIG-G para CIR, invoca o emitter pela CLI, compara
duas emissões byte a byte e inspeciona cabeçalho, símbolo e relocações. O
programa ligado fora do checkout executa cinco vetores e compara os
resultados com os avaliadores de inteiros da AILIG. Também verifica somas
encadeadas, saturação e overflow checked terminal em Linux. A fixture de fluxo
compara os valores do objeto executado com o interpretador do módulo CIR.
O negativo de overflow confirma que apenas o bloco escolhido pode disparar trap.
A fixture de chamadas aninhadas compara o resultado com o interpretador,
confere ausência de relocações e compara chamadas com um, dois e três
argumentos por pilha. Inclui negativos
de seleção do assembler, opcode sem regra e ausência de configuração de trap.

O [aceite M4](AILIG_M4_ACCEPTANCE.json) cobre o alvo Linux x86-64 experimental. Conversões e outros
tipos escalares, laços e memória além da pilha escalar permanecem fora desta
fatia.

## Despacho por tabela fechada

O emitter aceita `call.table` com alvos locais validados pela CIR.
A entrada adicional `(u32, u64) -> u64` recebe o seletor no primeiro
argumento. O código considera os 32 bits baixos e despacha por comparação
e chamada direta ao alvo local correspondente. Um seletor fora da tabela
dispara `UD2`. A emissão exige `--terminal-traps` para esse opcode.
A fixture exercita um seletor literal definido no próprio CIR, um desvio
com literal booleano e o valor máximo de `u64`.

## Ligação de objetos independentes

Use `--entry-symbol ailig_nome` para distinguir objetos compilados
separadamente que serão ligados ao mesmo executável. O símbolo deve ter
o prefixo `ailig_` e um sufixo de 1 a 58 letras ASCII, dígitos ou
underscores. O registro de emissão identifica o símbolo escolhido.

A fixture liga dois objetos AILIG à mesma entrada de processo e chama
cada símbolo pelo ABI M3, verificando resultados diferentes para os mesmos
argumentos. As chamadas da fixture resolvem símbolos no linker.

### Chamada direta entre objetos do mesmo CIR

Use `--split-function nome --partition caller` para emitir o objeto
chamador e `--split-function nome --partition callee` para emitir a função
separada. Forneça o mesmo CIR canônico e o mesmo descritor M3 às duas
emissões. A função extraída deve ser interna, folha e chamada diretamente.
O registro informa a partição, o símbolo e o hash da assinatura.

O símbolo hidden deriva da identidade do CIR, da função e do contrato M3.
A chamada usa `R_X86_64_PC32` com addend -4. O GNU ld resolve esse símbolo
na ligação estática e rejeita a ausência do objeto callee. A fixture
compara o executável ligado com o interpretador do CIR.

### Provedor compilado separadamente

Emita um CIR provedor com `--export-provider`. Na emissão do chamador,
informe `--split-function nome --partition caller --provider-cir provedor.json`.
O provedor tem uma função exportada. O backend confere a assinatura e o
corpo CIR contra a função folha de referência do chamador. O nome hidden
vincula o CIR do provedor ao contrato M3. Essa fatia ainda exige um corpo
de referência no chamador para validar e interpretar o programa completo.

## Pilha nativa e compilador instalado

A fonte de memória `m4_stack_u64.ailig` usa uma função linear
`(u64, u64) -> u64`, com alocação de pilha inicializada, gravação, leitura
e liberação de um `u64` local. O compilador resolve os acessos para slots
do frame e rejeita uso após a liberação. Heap, estáticos, ponteiros
brutos e CFG com referências permanecem fora desta fatia nativa.

Use `--source` com AILIG 0.4 escalar ou AILIG memory 0.4. O recibo inclui
o hash da fonte e seu mapa de origem para o CIR. O pacote Linux
x86-64 inclui o compilador e o descritor ABI. Execute
`python PREFIX/bundle.py native-smoke PREFIX` para compilar duas vezes da
instalação, comparar os objetos, inspecionar a desassemblagem, ligar com
GNU ld e executar o ELF fora do checkout. O recibo inclui os hashes do
linker, do executável e da desassemblagem.
