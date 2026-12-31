# Contratos nativos M10-B/C — recortes v1 executáveis

## M10 em desenvolvimento — 2026-12-31

O [plano modular 261](native-module-semantics.txt) resolveu o limite
de regiões na análise dos terminadores. Os planos 259, 261 e 258 cobrem
assinaturas, tipagem, quadros e proveniência. O plano 262 resolve os tipos de parâmetros por bloco e o 263 organiza a emissão por função. O host ainda aplica as operações de saída. Permanecem os três imports C e a
validação integral do bootstrap.


Implementação experimental Linux x86-64, System V AMD64. Preserva o
CIR 0.4 acíclico. Não constitui uma nova versão normativa da linguagem
nem um runtime genérico para todos os tipos. O objetivo é mover lógica
e percursos do host C para componentes AILIG e manter apenas a fronteira
de máquina e de sistema operacional em assembly.

## Heap v1: alocação autorizada

`mem.alloc` de u64, region local, representação native e capability
`heap` é suportado por ambos os emissores, com até cinco sítios de
alocação, DAG de até oito blocos e análise de propriedade por caminho.
O recorte exige uma única função exportada lógica (ref,u64)->u64,
não mistura stack e heap e não permite chamadas internas ou escape do
objeto. Cinco sítios não supõem cinco objetos simultaneamente vivos.
O verificador rejeita perda de proprietário, double free, uso após
free, junções incompatíveis e retorno de objeto ainda vivo.
A capacidade é identificada na CIR, mas **não concede autoridade**.

A exportação muda de nome: `ailig_entry_heap_v1` (ou o nome solicitado
acrescido de `_heap_v1` no emissor hospedado). O símbolo de duas
entradas não é emitido. A evidência do objeto registra o nome real.
O contrato físico, e não uma alteração silenciosa da assinatura CIR:

```c
typedef void *(*heap_allocate_v1)(void *context, uint64_t size, uint64_t alignment);
typedef uint64_t (*heap_release_v1)(void *context, void *address,
                                    uint64_t size, uint64_t alignment);
uint64_t ailig_entry_heap_v1(uint64_t *cell, uint64_t value, void *context,
                            heap_allocate_v1 allocate, heap_release_v1 release);
```

- O chamador fornece explicitamente contexto e dois callbacks confiáveis.
  Null em qualquer callback provoca trap antes da primeira alocação.
  Contexto pode ser null. Não há fallback implícito para malloc/stack.
- Allocate recebe size=8, alignment=8. Null é falha. Sucesso deve
  fornecer região válida, exclusiva e alinhada; o emissor verifica
  null, alinhamento e igualdade com a entrada emprestada ou qualquer
  região heap viva. Não é possível provar se endereço externo está
  mapeado apenas por aritmética: isso é responsabilidade do provedor.
- Release recebe exatamente a região própria viva; retorno 0 confirma
  liberação. O slot de propriedade é revogado após sucesso.
  Falhas de callbacks ou violações resultam em trap terminal (UD2),
  não em um retorno normal ou recuperação/unwind. Não há garantia
  de limpeza se um chamador externo interceptar um trap; o contrato
  exige término nessa situação.
- `ailig_heap_allocate_v1` e `ailig_heap_release_v1` são o provedor
  Linux explícito, com contexto null e tamanho/alinhamento 8. Usam
  o serviço assembly de mmap/munmap; não executam alocador C.
- `borrowed_heap`, `borrowed_heap_multi` e `borrowed_heap_branch`
  são executados com esse provedor real, inclusive instrumentação
  de múltiplas regiões simultâneas e ambos os lados da junção.
  `--asm` apenas emite código; não autoriza nem executa callbacks.

**Limite restante:** o *lowering* de heap da linguagem ainda só
aloca células u64 e não transfere propriedade entre funções. O runtime
de regiões abaixo já atende os buffers do leitor, mas ainda não é
uma operação emitida para programas CIR de heap arbitrário.

## Região variável v1: resize e empréstimo

O [ABI físico](../tools/bootstrap/runtime_abi.h) é um descritor de
32 bytes (base, bytes, geração, empréstimo ativo), com extensão lógica
de até 128 MiB, base alinhada a 8 e provedor explícito. O serviço
assembly consulta a regra AILIG allocplan (module.main 567) para
count × width, e o provedor Linux consulta module.main 263 para
mmap/mremap/munmap. Não depende de malloc em produção.

- Resize recebe count e width positivos ou (0,0) para liberar.
  Sucesso retorna 0; falha do provedor 1; contrato inválido 2.
  Falha preserva o descritor; o provedor deve preservar a alocação.
  Uma alteração real de tamanho avança a geração, sem wrap;
  mesma extensão é no-op. Liberação zera base e extensão.
  Retorno de sucesso desalinhado, com overflow ou sobreposto ao
  próprio descritor provoca trap terminal.
- Borrow recebe offset, comprimento não zero e geração esperada.
  Valida limites e ausência de empréstimo ativo. Retorna endereço
  e status 0/2. End-loan exige geração vigente e empréstimo ativo.
  Resize/release são rejeitados enquanto o empréstimo estiver ativo.
- A geração identifica a alocação/resize, não cada empréstimo.
  O descritor deve permanecer exclusivo e não ser copiado enquanto
  possui região. O chamador garante o mapeamento real, a validade
  dos callbacks e ausência de aliases usados após end-loan. Não
  há proteção contra acesso externo por ponteiro bruto, descriptor
  forjado, concorrência ou callback reentrante.
- No leitor Linux, table_new/table_grow e buffers temporários de
  fonte, subestruturas CIR e regiões de memória passam pelo novo
  contrato. As tabelas antigas têm adaptadores efêmeros; a pilha
  de DFS e cores mantêm descritores persistentes com empréstimo
  exclusivo até o fim da travessia. A adaptação portátil continua C.

## Iteração de bytes v1, com fuel explícito

`ailig_byte_filter_v1` é um executor nativo genérico para uma travessia
linear de bytes e lookahead de um byte. A regra de cada passo é uma
função escalar pura; a regra `bootstrap.module.normalizebyte` está
em AILIG. O executor é assembly SysV, não um laço C:

```c
typedef uint64_t (*byte_step_v1)(uint64_t byte, uint64_t next);
struct byte_filter_result { uint64_t written, status; };
struct byte_filter_result ailig_byte_filter_v1(
    const uint8_t *source, uint64_t length, uint8_t *destination,
    uint64_t capacity, uint64_t fuel, byte_step_v1 step);
```

- Os intervalos devem ser reais, não sobrepostos, sem overflow de
  endereço, capacidade de saída >= comprimento de entrada.
  Null + 0 é aceito; callback não nulo é exigido. O step recebe dois
  escalares (next=256 no fim), retorna byte 0..255 ou 256 para ignorar.
  Valor superior a 256 rejeita o passo.
- Cada passo consome um byte e uma unidade de fuel; no máximo um
  byte é produzido. Antes de executar, o runner verifica término e
  fuel. Resultado status=0 completo, 1 fuel esgotado (prefixo
  processado de tamanho fuel), 2 contrato inválido. written é a
  extensão efetivamente escrita, inclusive em resultado parcial.
  Inputs com contrato inicial inválido não escrevem nada.
- O callback deve obedecer à ABI, ser puro e terminar; a proteção
  por fuel limita o número de chamadas, não a instrução dentro de um
  callback arbitrário. O callback AILIG atual é acíclico.
- O percurso freestanding real usa o runner para a normalização
  CRLF, com fuel igual ao comprimento. A regra AILIG conserva CR
  isolado e ignora apenas CR seguido por LF. O terminador continua
  em span_write. A adaptação portátil de desenvolvimento conserva
  um loop C; a versão Linux estática não o usa.
- Testes abrangem fuel 0..8, final exato, page guard, 256 valores,
  intervalos nulos, sobreposição, overflow, capacidade curta e
  retorno inválido do step.

**Limite restante:** não é um lowering de CFG cíclico ou dos planos
hospedados de memória arbitrária. Reutilizar o contrato de
`structured_conditional_loop_0_4.py` (predicado, passo, fuel e
completed/fuel-exhausted) e os invariantes de
`structured_memory_conditional_loop_0_4.py` para estado tipado geral,
incluindo múltiplos slices, cursor e acumuladores. Não relaxar a
proibição de ciclos da CIR 0.4 nem permitir que um loan sobreviva a
uma realocação.

## Iteração escalar e prefixo de bytes v1

Dois runners adicionais em assembly, com callbacks puros AILIG:

- scalar_until(state,target,maximum,fuel,action,step): exige estado
  e alvo dentro do máximo, progressão estritamente crescente e
  resultado de cada passo <= maximum. Conclui ao atingir/superar o
  alvo; retorna o último estado e status 0/1/2. A ação 271 já
  governa o crescimento de tabelas; o loop C fica apenas no oráculo
  portátil. Fuel 32 no leitor, para MAX_ITEMS=1.048.576.
- byte_prefix(source,length,index,fuel,action,step): checa intervalos
  de endereço/índice antes do primeiro acesso, lê um byte por passo
  e retorna extensão consumida e status 0/1/2. O callback retorna
  0 para parar antes do byte, 1 para consumir, demais valores
  inválidos. As ações 119 e 127 já classificam strings/números CIR;
  cj_start usa o runner com fuel igual à extensão restante.

Os callbacks são confiáveis, terminantes e seguem a ABI SysV.
Esses runners não habilitam CFG cíclico em CIR 0.4 nem iteração
tipada sobre múltiplas regiões de memória. Esse próximo contrato
deve oferecer estado composto, autoridade de acesso e prova de
vida dos loans ao longo de cada passo.

## Máquina de palavras v1 — estado composto e regiões

`ailig_word_machine_v1` executa um plano AILIG com estado composto
(16 registradores u64 privados) e até oito regiões de memória.
O plano não recebe ponteiros, apenas escalares e índices; o executor
assembly é genérico, sem instruções específicas de grafo. O ABI
completo (estruturas, encoding e opcodes) está em
[tools/bootstrap/runtime_abi.h](../tools/bootstrap/runtime_abi.h).

- O chamador concede as extensões reais (count × width, width 4 ou 8,
  máximo de 128 MiB por região), direitos de leitura/escrita,
  valores escalares iniciais, PC inicial, ação do seletor, fuel e
  callback AILIG. Uma região vazia não permite acesso. Null,
  desalinhamento, overflow, extensão excessiva e flag inválida são
  rejeitados antes do primeiro passo.
- Regiões somente de leitura podem se sobrepor; qualquer interseção
  envolvendo uma região gravável é rejeitada. Escrita sobre o descritor
  ou configuração também é rejeitada. A autorização e a realidade
  do mapeamento continuam responsabilidade do chamador; callbacks
  puros e descritores imutáveis durante execução são pré-condições.
- O seletor puro recebe (program_action, PC, 0, 0), retorna uma
  palavra de instrução; RULE chama uma função AILIG com ação e três
  escalares registrados. A máquina resolve READ/WRITE exclusivamente
  por índice no grant. Aritmética ADD/SUB/ADDI verificada; SHR 0..63;
  WRITE de u32 rejeita truncamento. Comparações são unsigned.
  Cada instrução, inclusive HALT, gasta uma unidade de fuel.
  Status 0 concluído, 1 exaurido, 2 inválido; falha não desfaz
  gravações anteriores. O callback é confiável e terminante.
- A ação 16 de `bootstrap.graph.main` seleciona o plano de 111
  instruções. O código AILIG comenta cada PC e seu efeito; os
  seletores são DAGs acíclicos de funções escalares, não um CFG
  cíclico codificado como CIR 0.4. PC 0 valida offsets CSR, monotonidade,
  limites de arestas e raízes; PC 29 percorre o grafo (DFS),
  agenda raízes/arestas, controla cores e pilha, devolve 0/3/4.
  Ações 0–3 e 11–15 continuam governando as transições puras.
- O plano v1 permanece disponível para grants fixos. O percurso
  dinâmico nativo usa agora a máquina v2 descrita abaixo. C não
  executa mais o laço de validação/DFS no leitor Linux. No freestanding memory 0.4, grafos de até oito
  blocos e quatro funções usam a mesma máquina com scratch em
  pilha, eliminando também os dois fechamentos transitivos C
  do percurso nativo. O controle portátil conserva seu algoritmo.
- Testes: instruções, combustível, grants vazios/alinhamento/overflow,
  sobreposição e proteção de configuração, limites u32, guard page,
  1.500 grafos (oráculo recursivo independente, negativos) e cadeia
  de 4.096 vértices. O gate de composição cobre CFGs, chamadas e
  rejeição canônica de ciclos e referências inválidas.

**Limite v1:** regiões estáveis durante o plano; sem transferência
interprocedural de propriedade ou estado de tipos arbitrários.

## Máquina de palavras v2 — regiões próprias e materialização CSR

`ailig_word_machine_v2` amplia o executor compartilhado sem alterar
o ABI v1. O chamador seleciona por máscara regiões inicialmente vazias,
graváveis, com largura fixa (4/8), e fornece grant explícito de resize.
O opcode 16 RESIZE recebe a contagem do registrador a e o índice da
região no imediato; zero libera. O opcode 17 COUNT lê a extensão.
V1 rejeita ambos. O executor mantém views e descritores privados,
resolve a dimensão via ação 567 e usa o serviço de regiões v1.
O provedor deve preservar prefixo, manter alinhamento e respeitar a
extensão; o executor zera o novo intervalo, inclusive após shrink.
Sobreposição com frame privado, configuração, descritores, grants
originais ou regiões vivas incompatíveis é violação de contrato.
Status 3 indica falha de recurso; em toda saída normal (HALT, fuel,
instrução inválida, falha de provedor) o executor libera as regiões
próprias vivas. Violação do contrato de sucesso ou falha de liberação
é terminal (UD2). Não há exportação de ponteiros nem de propriedade;
grants externos continuam nas mãos do chamador.

- A ação 17 de graph.main estende o plano DFS v1: após validar CSR,
  aloca cores compactadas e cresce a pilha somente quando necessário,
  com teto no número de vértices. C não aloca, empresta ou libera
  esse scratch. A ação 22 percorre todas as raízes implicitamente,
  sem vetor de índices.
- A ação 18 materializa CSR de máscaras (ações puras 19/20);
  a ação 21 preenche intervalos delimitados de offsets. O caminho
  nativo de grafos pequenos e o preenchimento de linhas usam esses
  planos; a referência portátil C continua independente.
- Testes de realocação móvel, memória suja, preservação, limites,
  falha por alocação, fuel, limpeza, grants e traps do provedor;
  512 casos de materialização CSR, raízes implícitas e 1.500
  grafos com oráculo independente.

**Limite v2:** propriedade local ao plano, não exportável. V3
oferece a transferência explícita abaixo; não altera este ABI.

## Máquina de palavras v3 — transferência e índice AILTOK01

`ailig_word_machine_v3(plan, mask, provider, output, slot)`
reusa o executor, exige um descritor regional v1 inicialmente todo zero
e um slot próprio designado, distintos de todos os grants, metadados
e frame. O opcode 18 PUBLISH é terminal, devolve reg[a] e transfere
somente aquele slot (vivo e indicado no imediato). O executor libera
as demais regiões antes de copiar o descritor. HALT normal, fuel,
instrução inválida ou erro de alocação não publicam nada. O destinatário
passa a possuir a região, com geração preservada e sem empréstimo,
e deve liberá-la pelo mesmo provedor. Não reutilizar descritor sem
liberar e zerar. Não há rollback de grants externos. A publicação
é síncrona; não constitui sincronização concorrente. V1/v2 não
aceitam PUBLISH.

Grants de bytes (width=1) são somente leitura em v3. READ lê um byte,
e READ_LE32 (19) lê quatro bytes little-endian de índice arbitrário
com verificação de todos os quatro bytes antes do load. Não há cast
de endereço dentro do plano. Os contratos de alias do provedor
incluem o descritor de saída. A violação de contrato continua terminal.

A ação 23 de graph.main fornece um plano AILIG de 56 instruções.
Recebe count e tamanho da fonte, verifica o extent exato dos registros
AILTOK01 de 16 bytes, valida intervalos e sequência usando as ações
599/607 de module.main, agrupa linhas e materializa uma região u32
com quatro palavras por token (evento, comprimento, offset de fonte,
limite exclusivo da linha em palavras; zero fora do primeiro token).
A ação 24 empacota dois escalares u32 para compartilhar as regras.
PUBLISH devolve número de linhas e transfere o índice completo;
framing inválido usa HALT zero, sem região publicada.

O caminho síncrono nativo `layout_validate_tokens` recebe o owner,
reserva a tabela de linhas pelo número exato e converte os offsets
em views temporárias no mesmo armazenamento. Texto apenas emprestado
da fonte, sem cópia de linhas/texto nem vetor de tokens temporário;
o owner é liberado ao final, inclusive em falhas. A API externa
`layout_decode` conserva a semântica anterior de cópia independente,
e o controle portátil permanece. Ainda há ponteiros no layout C:
a adaptação, prologue, links de funções/blocos, nomes, validação
semântica e emissão não foram inteiramente migrados. V3 não é
lowering geral de efeitos de propriedade na CIR 0.4.

Evidência: teste de transferência, empréstimo/liberação pelo
destinatário, falha de recurso/fuel/instrução, descriptor não vazio,
alias, LE32 em página protegida, 512 índices comparados com oráculo
independente e entradas corrompidas; injeção de falha no percurso
real layout_validate_tokens. Ver native-word-machine-v3.txt.

## Índice de árvore JSON CIR em AILIG (extensão v3)

READ_PREFIX (20) recebe índice de byte válido e largura de 1 a 8,
lê apenas os bytes disponíveis e completa o restante com zeros,
em little endian. A largura é um registrador, não um ponteiro.
Grants de bytes somente leitura admitem até 128 MiB; isso preserva
o contrato de entrada CIR de 64 MiB. As autorizações v1/v2 e os
limites de regiões de palavras não mudam.

A ação 25 de graph.main seleciona 192 instruções, com estado em
16 registradores, fonte somente leitura, tabela própria de nós e
pilha própria de 33 quadros de três palavras. O seletor compilado
é AILIG, gerado por tools/bootstrap/generate_json_plan.py (editor
opcional com --check, não usado na reconstrução).
As ações 111/119/127/151/183/559 de module.main permanecem as
regras de classificação, prefixo, ordenação, crescimento e
transição de contêiner; 24 empacota bytes/span e 26 mapeia aspas
delimitadoras a zero para a comparação de chaves.

O plano mantém índices, nunca ponteiros. Escreve cada nó preorder
em três u64: offsets bruto/string empacotados, bytes/span,
count de filhos diretos e ordinal de um em diante. O cabeçalho
de três palavras contém os contextos de origem e strings e o tamanho.
Rejeita truncamento, escapes, caracteres fora do subconjunto,
profundidade superior a 32, chaves não estritamente crescentes e
limites anteriores de número/string/árvore. Cresce a tabela
sob demanda. PUBLISH transfere o owner regional após liberar
a pilha, com valor que empacota bytes consumidos, número de nós e
flag null. HALT zero indica sintaxe inválida, HALT UINT64_MAX
indica limite de recursos; sem publicação. O chamador ainda exige
consumo integral para um CIR válido.

O leitor Linux preserva os offsets imutáveis em registros de 24 bytes
e resolve endereços sob demanda pelo ordinal e cabeçalho compartilhado.
Delimita strings na cópia existente; não reescreve cada nó em ponteiros. O owner permanece
com cj_parser até a liberação, inclusive em erro semântico/emissão.
A implementação C de análise permanece exclusivamente portátil, como
controle diferencial. Comparações de metadados, 1.566 amostras
diferenciais (516 também com oráculo independente), página protegida,
entrada grande e falhas de alocação verificam o contrato.

## Consumo de campos e reorganização de símbolos

PAIR_PREFIX (21, apenas v3) compara posições de dois grants de bytes
somente leitura através de callback escalar. Evento 2 continua; demais
eventos de 0 a 255 encerram; o resultado empacota quantidade avançada
e evento. Cada par consome combustível; índices e limites são conferidos
antes da leitura. Não é uma instrução específica de JSON.

Ação 28 seleciona 60 instruções AILIG para lookup/schema de objetos:
percorre subárvores por span, usa as regras 191/199/207 e compara strings
delimitadas dentro dos grants. Retorna ordinal relativo ou zero.
Ação 29 seleciona 38 instruções para reorganizar a tabela de símbolos:
lê slots de 112 bytes, calcula FNV-1a (ações 30/32), aplica máscara (31)
e faz sondagem linear em índice novo. C retém alocação e publicação
transacional; falha preserva a tabela anterior. Controle portátil C
continua separado. Os seletores são versionados; gerador opcional
generate_index_plans.py --check verifica sua atualização.

## Busca, inserção e vínculos dos tokens

A ação 33 executa FNV-1a, sondagem linear limitada, validação de IDs
e comparação exata de nomes binários por intervalos de até oito bytes;
retorna slot ID (zero se ausente) e ordinal do bucket. A ação 37
calcula o deslocamento de slot validado. Ação 35 recebe grants separados
para um slot u64, um bucket u32 e o nome somente leitura; grava valor,
comprimento e nome empacotados (regra 34), publica o bucket por último.
C conserva aquisição e expansão das regiões, atualização do contador
e leitura do valor resolvido. Removida a rotina AMD64 específica
ailig_bucket; o executor genérico e o controle C portátil permanecem.

A ação 39 recebe o índice AILTOK01 previamente validado pela ação 23,
bytes de origem e tabela de linhas de quatro u32. Valida prologue
(versão, módulo e perfil), classifica nomes reservados (ação 38), usa
a regra 615 para localizar início, bloco e fim e grava start/count/next.
Retorna fechado/aberto ou inválido; nenhum ponteiro é produzido.
C apenas materializa as views de token e linha, retém owner e coordena
o ciclo de vida; layout_decode externo mantém a cópia e controle C.

## Agenda semântica e eventos normalizados

A ação 40 converte o índice AILTOK01, o texto e o índice de linhas
em metadados imutáveis de três palavras por linha (24 bytes):
start/count, next/flags, primeiro token empacotado. Flags registram
evento 1 sem NUL, export e segundo token entry (regra 47). O plano
não lê ponteiros C. A tabela é exclusiva do caminho estático Linux;
a API layout_add/layout_decode externa mantém o controle original.

A ação 41 usa o cursor 32 de declaration.body por regra 48
(índice/total empacotados), calcula tamanho e terminador. Ação 42
preenche ordinais de tokens e seletores reservados de separador,
entry e end no buffer existente. C aloca e materializa views.
Os resultados de layout_events continuam emprestados até próxima
chamada ou layout_free.

A ação 44 calcula a agenda de declarações/corpos do módulo ou função,
limitada pela quantidade de linhas. Usa o cursor puro module.main
(regra 45), metadados e flags. Publica um owner u32 de no máximo
count+1 entradas; cada request empacota índice absoluto e fase.
Sentinela UINT32_MAX registra erro estrutural após requests anteriores,
para não suprimir erros semânticos já encontrados. C executa em ordem
layout_declare/validate_block/layout_function e o gate de grafo;
não há callback de semântica inteira dentro do executor. Owner é
liberado em todos os caminhos. Falha de aquisição retorna -2.
Há custo explícito adicional de 24 bytes por linha e agenda regional
de 4*(count+1) bytes; otimização fica para M10.1.

**Limite:** leitores acessam strings NUL e endereços sob demanda;
C ainda adapta views e executa validações semânticas individuais,
registro de tipos/operandos, proveniência, emissão e coordenação
de storage. Não é lowering geral de loops/ownership da CIR.
Nenhuma das três importações layout_* é eliminada por essa migração.

## 2026-12-28 — Assinaturas, parâmetros e literais

Ação 51 (133 instruções) governa a leitura do cabeçalho AILTOK01
original: nome, ordenação lexical de parâmetros, transições decimais
de capacidade e sufixo sintético de bloco. Regra 50 despacha somente
a transição escalar declaration.signature; regra 49 empacota bytes.
Publica descritores de estado final, quantidade, tipo e ordinal.
Ação 52 (59) transforma os descritores em registros de parâmetros
de 112 bytes, com extensão exata e nomes copiados por READ_PREFIX.
Ação 53 (19) valida payloads emprestados byte a byte com a regra 54
(value.main), consumindo inclusive o evento final. O caminho portátil
mantém o laço C independente; a rota estática Linux não os usa.
C ainda concede regiões, aplica records_put (registro persistente),
resolve escopos, agenda requests e materializa views. Descritores
ocupam até 16+16*min(tokens_do_cabecalho,limite) bytes; a área de
parâmetros ocupa 112*quantidade bytes, ambas liberadas no retorno.
Próximo: retirar os laços de operandos, operações pontuadas e fluxo
de validate_block/layout_flow; depois proveniência, emissão e lowering
geral de efeitos tipados. Três imports layout_* permanecem, M10 aberto.
Otimização profunda em M10.1; sem benchmarks durante a migração.
Evidência: bootstrap/native-signature-plans.txt.

## 2026-12-28 — Corpos, fluxo, pré-emissão e capacidade

Na rota Linux, as ações 57 (52 instruções), 60 (357) e 62 (153)
controlam cursor, componentes de operação pontuada, operandos, tipos
esperados, argumentos e terminadores. O host executa requests delimitados
de lookup, registro de chamadas, binding e validação de payloads; não
percorre esses elementos como no caminho portátil independente.
A ação 65 (68) valida texto e inventaria tipos escalares antes da emissão
CIR; a ação 67 (23) compara nomes por regiões de bytes delimitadas.
C ainda concede regiões, publica registros persistentes, materializa
views e emite saídas. Não é lowering geral de efeitos.

O perfil nativo de memória passa de 4 funções/8 blocos para 31 de cada,
com controle CSR AILIG e duas cores por vértice em u64. O backend Python
acompanha o limite; portas e células permanecem inalteradas.
Casos reais aceitos até 31 e rejeitados em 32. O bloqueio estrutural
agora é a representação fixa de adjacência, alcance e proveniência:
bit 31 é reservado; ampliar sem bitsets dinâmicos introduziria overflow.
A área temporária fixa cresceu, limitada por asserção de 128 MiB;
dimensionamento fino e performance ficam para M10.1.

Próximo: representação dinâmica delimitada para grafos/proveniência,
emissão e lowering de efeitos tipados. Permanecem os três imports
layout_validate_tokens, layout_process_cir e layout_freestanding_source.
M10 aberto: ligação sem scopes.c e reprodução independente pendentes.
Evidência: bootstrap/native-body-effects-and-capacity.txt.

## 2026-12-28 — Topologia dinâmica e transições de proveniência

Superado o limite artificial de 31 vértices. Ação 72 (58 instruções)
valida CSR, calcula graus de entrada e publica a ordem topológica em
fila de tamanho exato; CFG exige raiz única entry, chamadas usam todas
as raízes e ordem invertida para resumir callee antes do caller.
A representação usa índices u32 e arrays de tamanho do grafo, sem
máscaras por identidade de vértice. O controle portátil executa
Kahn independente; o controle Python usa seu ordenamento de dependências.
Blocos agora têm regiões de armazenamento por função, crescem sob
ownership explícito e são liberados mesmo em falha. Os tipos de
assinatura repetidos são compartilhados durante a emissão.

Ações 73 (33 instruções), 74 e 75 governam cursor e transições de
empréstimo/propriedade por operação: origem viva, alocação, free,
não-alias de argumentos e substituição de origem do retorno. O
host materializa registros de três palavras e estados compactados,
publica identidades de free e aplica junções/terminadores e saída.
As máscaras de oito bits restantes designam somente as duas origens
de argumento e até cinco células locais (ABI), nunca vértices.

Validados módulos de 64 funções dependentes e 255 blocos/510 slots
com execução nativa, e junção em 74 blocos nos dois caminhos.
Permanecem limites formais de CIR memória 0.4 (64 funções, 4096
blocos totais, 10000 operações) e frame escalar de 4096 bytes;
65 funções e 256 blocos de dois slots são rejeitados. Não se alterou
o schema congelado nem o limite de profundidade do intérprete.
Plano 72 testado até 1025 vértices; isso não amplia o perfil CIR.
Regiões dos blocos mantêm orçamento agregado de 128 MiB; a
folga de storage por bloco e a performance são frentes M10.1.

Próximo: migrar junções/terminadores de proveniência, materialização
e emissão de CIR/freestanding e lowering geral de efeitos tipados.
Três imports layout_* continuam, ligação integral sem scopes.c e
reprodução independente pendentes. Sem benchmarks.
Evidência: bootstrap/native-dynamic-topology.txt.

## 2026-12-28 — Junções de proveniência e agenda de emissão nativa

Ações 76 (35 instruções) e 79 (65) agora governam a entrada de
blocos, junções, transferências de origem/proprietário, estado vivo e
retornos. Regras 77/78/80/81 empacotam slots, verificam autoridade,
não-alias e combinam origens. A concessão por vértice tem oito células
u32 (três origens, três proprietários, live, initialized); AILIG lê
e escreve diretamente os estados no percurso topológico. O host fornece
índices de alvo/slot e tags, sem executar os laços semânticos de
proveniência na rota Linux. O caminho portátil independente mantém
essas verificações como controle.

Ações 83 (31 instruções) e 86 (79) governam as solicitações de emissão
de operações e terminadores do perfil de memória emprestada. Regras
84/85 escolhem a sequência e empacotam índice de operação/célula;
o plano expande verificações de células heap. A ação 86 calcula
transferências de slots, offsets, condição, salto e retorno. C liga
as solicitações admitidas às funções de fragmentos tipados e símbolos;
não escolhe a ordem de instruções pelo opcode nessa rota.
Grants temporários: até dez palavras u64 por operação de um bloco,
30 células u32 por terminador, sem nova alocação persistente.
O prólogo/epílogo e os demais perfis de emissão permanecem C.

Os testes confirmam CIR e assembly idênticos ao controle para os
casos promovidos, inclusive 64 funções e 255 blocos, negativos de
alias/ciclo tardios, heap, e 256 oráculos de junção. Não houve
mudança de contrato, de limites formais nem benchmarks.

Próxima frente: generalizar emissão de solicitações tipadas para
outros perfis e reconstrução CIR, converter materialização de campos
e efeitos de saída em lowering nativo explícito. Os três imports
layout_* permanecem; autonomia exige ligação integral sem scopes.c,
reprodução independente e gate completo da reconstrução corrente.
Evidência: bootstrap/native-provenance-emission.txt.

## 2026-12-28 — Emissão de perfis escalares, buffers, bytes e registros

A ação 87 (99 instruções), a regra 88 e o empacotamento 85
governam a sequência de fragmentos do perfil escalar de memória,
buffers fixos, arrays de bytes e spans. O plano agenda prólogo,
operações, expansão dos literais e retorno. A ação 89 (130
instruções) agenda a emissão de registros: marca a ocupação dos
campos de entrada em células u32, encontra padding, zera o destino e
seleciona cópias de 1/2/4/8 bytes na ordem canônica.
Os grants temporários são limitados por operação, pela capacidade
de 512 literais e pelos 64 bytes/8 campos de registros; não há nova
alocação persistente. O C fornece descritores validados, resolve
offsets auxiliares por regras AILIG e liga solicitações a fragmentos,
incluindo formatos por largura. A rota portátil anterior permanece
como controle independente.

A migração ainda não elimina os três símbolos C de entrada.
A reconstrução e serialização CIR, prólogos de funções emprestadas,
materialização de campos, ligação dos efeitos de saída e orquestração
da validação continuam frentes M10; não antecipar benchmarks M10.1.
Evidência: bootstrap/native-profile-emission.txt.

## 2026-12-28 — Agenda de serialização CIR e projeção de registros

Ações 90 (124 instruções), 92 (117) e 93 (142), regra 91 e
empacotamento 85 migram a sequência de emissão canônica para
memória escalar, buffers, arrays/spans de bytes, DAGs emprestados
e registros. A regra 91 normaliza os descritores das operações
de bytes, chamadas e constantes; a regra 519 já existente fornece
os descritores das operações de memória restantes. A ação 90
agenda atributos, operandos, expansão de literais, delimitadores,
tipos de resultado e encerramento. A ação 92 agenda cabeçalhos,
parâmetros, operações e terminadores, incluindo a ordem canônica
false/true dos argumentos de desvios. A ação 93 agenda descritores,
projeções, seleção de campos e identifica tipos primitivos únicos
pela ordem da primeira ocorrência de largura já validada.

O C fornece metadados e nomes válidos, materializa as solicitações
em fragmentos tipados, resolve hashes e mantém a publicação
transacional; a lógica portátil anterior permanece como controle.
Grants temporários limitados a 10 palavras por operação + 514
para literais, 40 por bloco e 64 por agenda de registro, sem nova
alocação persistente. A validação completa e a ABI não mudaram.

Próxima frente: ordem e deduplicação de descritores das interfaces
gerais, montagem de assinaturas, efeitos de selagem/publicação e
prólogos emprestados; então substituir as três entradas C por
orquestração produzida em AILIG. A ligação sem scopes.c ainda falha
nos três imports layout_*. Gate integral de reconstrução e reprodução
independente pendentes. Sem benchmarks durante M10.
Evidência: bootstrap/native-cir-emission.txt.

## 2026-12-28 — Frente vertical: primeira entrada C, extração freestanding

Prioridade operacional M10: eliminar integralmente a necessidade de
layout_freestanding_source, depois layout_process_cir e
layout_validate_tokens, compartilhando a infraestrutura necessária.
Não contar renomeação de símbolos, wrappers ou trampolins que ainda
dependam de scopes.c como remoção de uma dependência.

Ações 94/95/96 (87/35/39 instruções) agora executam o scanner de
campos com atribuição parcial, busca/contagem exata de padrões e
leitura de inteiros/listas de literais. Reutilizam políticas de
escaneamento do módulo e validação/acumulação de u64 da declaração.
A ação 99 (47 instruções) e regra 100 constroem diretamente em AILIG
o índice de linhas normalizadas: triplas u32 de início, comprimento
e classe. A publicação usa V3 com concessão de região própria,
dimensionamento exato pelo número de LF e transferência somente
após consumir todo o texto e conferir a quantidade de linhas.
Memória, DAGs emprestados e projeções de registros consomem esse
índice; a busca textual de rota também utiliza os planos.
C aplica os spans às estruturas existentes e vincula efeitos
de memória; caminho portátil preservado como controle independente.

A entrada C ainda não foi eliminada. Restam materialização e
propriedade dos descritores m4/borrowed/projection, validação
semântica das operações de memória simples/bytes, montagem geral
de interfaces/assinaturas e orquestração dos efeitos de saída.
A próxima frente vertical é transferir esses descritores e a
validação de operações para AILIG e concluir a orquestração
freestanding; não declarar import removido antes de ligação real
sem sua implementação C. Gate integral/reprodução independente
pendentes; não realizar benchmarks antes do M10.1.
Evidência: bootstrap/native-source-extraction.txt.


## M10 — políticas de memória, nomes e layout (2026-12-28)

Ações 101/102/110/112 de graph.ailig executam a validação de
tipos e empréstimos locais (incluindo expiração e retorno),
operações de bytes/slices (incluindo exclusividade de escrita),
busca exata de nomes em regiões de bytes somente leitura e cálculo
de offsets/alinhamento/tamanho dos registros. Regras 103/104/105/111
classificam opcodes, assinaturas, pares de tipos e stride; bindings
106–109 e 113–114 reutilizam as regras de declaração/módulo.
C materializa metadados de operações, valida cabeçalhos e nomes,
resolve campos de projeção, vincula regras e copia offsets.
As validações anteriores continuam no perfil portátil.

Stage1 e stage2/run1 reconstruídos do M9 real são idênticos.
230 comparações CLI, oráculos diretos positivos/negativos, runtime,
composição, execução de memória/registros e falhas de alocação
passaram. Auditoria de ligação confirma os mesmos três imports.
Próximo: transferir materialização/propriedade de descritores,
interfaces/assinaturas e orquestração de efeitos freestanding;
depois eliminar layout_freestanding_source por ligação integral.
layout_process_cir e layout_validate_tokens continuam na fila.
Gate integral e reprodução independente ainda pendentes; sem
benchmarks nesta etapa. Evidência: bootstrap/native-memory-policy.txt.


## M10 — blocos emprestados e assinaturas (2026-12-28)

Ações 115/116/117 de graph.ailig (119/24/61 instruções)
controlam a evolução da tabela de tipos de blocos emprestados,
checagem de operandos/chamadas e ordinais/contagem de alocações,
compatibilidade de portas e ausência de aliases em arestas,
deduplicação das seis formas de assinatura e seleção de export.
O host fornece metadados de operandos resolvidos e descritores;
a máquina escreve tipos, ordinais e vínculos de assinatura.
A versão C portátil permanece como controle.

Stage1 reconstruído do M9 real. 230 comparações CLI e 252 fontes
mutadas (249 rejeitadas), oráculos diretos, composição, runtime,
injeção de falhas e tokens raw aprovados. A ligação sem scopes.c
confirma três imports C. Ainda restam materialização/ownership de
descritores e regiões, coleta de metadados/CSR, cálculo de frames,
acabamento de interfaces e coordenação dos efeitos freestanding.
Priorizar o percurso integral de layout_freestanding_source antes
de layout_process_cir e layout_validate_tokens; não maquiar imports
com wrappers. Gate integral e reprodução independente pendentes.
Sem benchmarks. Evidência: bootstrap/native-borrowed-types.txt.


## M10 — descritores, CSR, frames e máquina V4 (2026-12-28)

Ações 118–123 de graph.ailig (23/31/43/30/25/29 instruções)
extraem arestas de chamada diretamente dos descritores, geram CSR
dos blocos, calculam bases/frames/ABI heap, validam limites globais
e offsets do grafo de funções, materializam campos textuais e
separam/restauram delimitadores. Reutilização da ação 110 para
nomes de funções, blocos e campos de projeção.

Impedimento estrutural resolvido nesta frente: V3 só permite
concessões de bytes de leitura. V4 acrescenta concessões fixas
graváveis, WRITE u8, WRITE_LE32 e WRITE_PREFIX de 1–8 bytes,
com limites exatos, rejeição de truncamento, alias e controle.
V1–V3 preservadas; bytes owned ainda não admitidos. Instrução
inválida não escreve parcialmente; escritas anteriores não são
revertidas. O primitive host continua assembly, não um wrapper C.
Frames agora escrevem bases nos próprios descritores via V4;
scan_fields aplica spans sem memcpy e a orquestração de fonte
não altera delimitadores em laços C. Alocação e propriedade
dos descritores, vinculação de efeitos e emissão ainda no host.

Stage1 reconstruído do M9 real. 1112 comparações (230 CLI,
252 mutações e 630 normalização/terminação), oráculos V4 de
limites/página protegida, runtime, composição, memória/registros,
falhas de alocação e tokens raw aprovados. Três imports diretos
permanecem. Próximo: usar V4 para materializar mais descritores
m4/borrowed/projection, ownership e interface/efeitos freestanding,
até ligar sem layout_freestanding_source; demais imports depois.
Gate integral e reprodução independente pendentes. Sem benchmarks.
Evidência: bootstrap/native-descriptor-csr-v4.txt.


## M10 — operandos, arestas e capacidade: compactação do bootstrap

Ações 124 (114 instruções) e 127 (65) materializam operandos
e arestas de fonte diretamente nos descritores V4; ações 125/126
classificam operações/chaves e 128 define crescimento limitado
dos descritores borrowed. Extração de literais, referências,
callee, heap, argumentos e destino sai dos laços C; lista de
literais mantém o plano existente. O perfil C portátil é preservado.
O host ainda possui/aloca regiões, coordena efeitos e emissão.

Bloqueio real: graph.ailig atingiu 1.069.527 bytes e o stage1
rejeitou a entrada acima de 1 MiB. Seletores gerados compactados,
sem alteração das palavras de instrução preexistentes nem do
limite do leitor. Fonte final: 792.457 bytes; guard no gerador.

Stage1 reconstruído do M9 real; 1.112 comparações funcionais
(230 CLI, 252 mutações, 630 normalização), oráculos de operandos,
arestas e crescimento, runtime, composição, memória/registros,
falhas de alocação e tokens raw aprovados. A ligação sem scopes.c
ainda exige os três imports diretos. Próximo: ampliar a migração
da travessia e materialização dos descritores, decodificação CIR,
ownership e efeitos até eliminar layout_freestanding_source;
depois layout_process_cir e layout_validate_tokens.
Gate integral e reprodução independente pendentes; sem benchmarks.
Evidência: bootstrap/native-source-operands-growth.txt.


## M10 — roteamento e sequência de descritores freestanding (2026-12-28)

Ações 129/130 (78/80 instruções) materializam cabeçalhos de
operações/funções e parâmetros de blocos borrowed com grants V4.
Regras 131/132 classificam tags e acumulam flags do roteamento.
Ação 133 (208 instruções) classifica a fonte e conta funções em
uma única passagem de bytes. Ação 134 (85 instruções) valida a
sequência de funções/blocos/operações e reusa a coluna kind do
índice de linhas para publicar requests com índices explícitos.
Não há nova tabela ou alocação para o schedule; offsets e
comprimentos das linhas são preservados. O host vincula e possui
regiões, aloca descritores e executa efeitos; C portátil preservado.

Corrigida a truncagem de imediatos do gerador; valores fora de
32 bits são rejeitados antes da codificação. graph.ailig:
878.563 bytes, ainda abaixo do limite de 1 MiB.

Stage1 reconstruído do M9 real; 1.102 comparações (220 CLI,
252 mutações, 630 normalização/terminação), 512 combinações de
roteamento, oráculos de headers e schedules (incluindo fronteiras
255 blocos/256 operações), runtime, composição, memória/registros,
falhas de alocação e tokens raw aprovados. A auditoria de ligação
ainda encontra três imports C. Próximo: transferir materialização
dos demais descritores (M4/projection e CIR), propriedade e
coordenação de efeitos até eliminar layout_freestanding_source;
depois layout_process_cir e layout_validate_tokens.
Gate integral e reprodução independente pendentes; sem benchmarks.
Evidência: bootstrap/native-source-headers-schedule.txt.


## M10 — proprietário de bytes V5 e saídas nativas (2026-12-28)

Bloqueio estrutural da eliminação dos imports C: V4 só escreve
em concessões fixas de bytes; o plano não pode adotar/redimensionar
um buffer existente entre operações. V5 acrescenta concessões
owned de bytes e um único proprietário de bytes retomável,
transferido após preflight e devolvido em toda saída normal,
inclusive erro/fuel/falha de alocação. Outros owners são liberados.
O descritor anterior é preservado se o preflight falhar; operações
já realizadas não são revertidas. MOVE_BYTES(24) valida intervalos
completos, permissão e fuel antes de escrever; sobreposição na mesma
concessão tem semântica memmove. V1–V4 preservadas. O host assembly
fornece apenas mecanismo genérico, sem lógica de compilador.

Ação 135 (38 instruções) assume reserva/crescimento e inserção/
anexação em buffers de saída, tanto privados quanto emprestados.
Selagem e fragmentos usam o mesmo plano. Ação 136 (49 instruções)
assume alocação, materialização e terminação do arena de strings
CIR e valida spans/ordinais; removido o laço C de cj_parse e a
alocação/cópia inicial de strings em layout_process_cir.
A propriedade do output público e a ABI portátil são preservadas.
C ainda vincula os descritores a ponteiros e as operações de efeitos;
não se considera removido nenhum import.

Stage1 reconstruído do M9 real; 1.102 comparações funcionais,
1.785 combinações de movimentos sobrepostos, oráculos de retomada,
limites/fuel, falhas, arena e edição de saídas. Runtime, composição,
M4/M9, falhas de alocação e tokens raw aprovados. graph.ailig
895.553 bytes; limite 1 MiB preservado. Sem benchmarks.

Ordem de fechamento (não avançar M11 antes do M10):
- layout_freestanding_source: completar extração M4/projection,
  construção e travessia de descritores indexados, substituir a
  coordenação de serialização/emissão por planos de saída V5.
- layout_process_cir: usar índices de nós/strings no lugar de
  vistas/ponteiros C para verificação, resolução e emissão;
  integrar mesmos descritores e planos freestanding.
- layout_validate_tokens: eliminar vistas de ponteiro e ownership
  C de escopos/assinaturas, usar agendas indexadas e emissão
  autônoma, incluindo a revalidação do CIR resultante.
Cada import só é fechado por ligação real sem scopes.c.
Gate integral e reprodução independente pendentes.
Evidência: bootstrap/native-output-v5.txt.

## M10 — extração de projeções e agenda M4 (2026-12-28)

Ações 137 (121 instruções) e 138 (185): leitura da assinatura de
registros e materialização do módulo, parâmetros, campos, tipos,
identificadores e argumentos record.make diretamente no descritor
privado, com duas concessões delimitadas e índice de linhas. Até oito
campos por lado, terminadores e capacidades explícitos; re-encoding
canônico permanece obrigatório. O caminho nativo não usa r_parse,
scan_fields nem o laço C para extrair projeções.

Ação 139 (156): parâmetros, tags e largura do bloco de entrada M4
gravados diretamente no descritor. Ação 140 (41): agenda in-place
das linhas M4, fixa os índices de operações e a contagem antes da
materialização; sem contador/parser C após entry. Retornos M4 e
borrowed usam o materializador de campos delimitados, sem varargs.
Preservado o caminho C portátil; o adaptador nativo ainda vincula
regiões, tipos de buffer, efeitos e emissão.

graph.ailig: 989.623 bytes de 1.048.576 (58.953 disponíveis).
Próxima frente estrutural: particionar ou compactar os seletores
gerados antes de ultrapassar o contrato; manter o manifesto M9 e
o gate de reprodução. Depois, completar a coordenação de descritores
e efeitos/serialização, incluindo as rotas CIR, sem esconder imports
atrás de wrappers. Auditoria de ligação ainda exige
layout_freestanding_source, layout_process_cir, layout_validate_tokens.
Nenhuma das três dependências está encerrada. Sem benchmarks.
Evidência: bootstrap/native-source-projection.txt.

## M10 — compactação comprovada e descritores diretos (2026-12-28)

Resolvido o próximo limite estrutural do gerador: compartilhar duas
continuações terminais por chunk de seletores, preservando o mesmo
conjunto de palavras de instrução, destinos distintos e PC inválido
igual a zero. O graph.ailig caiu de 989.623 para 846.754 bytes só
com a compactação. Comparação exaustiva do executável AILIG de M9
antes/depois: 58 seletores, 4.570 palavras e 232 PCs de fronteira,
todos idênticos (audit_selector_compaction.py).

Novos planos:
- 141 (33 instruções): seleção de filho CIR por índice/spans
  sobre nós packed, sem laço C em m4_item.
- 142 (81): leitura delimitada dos metadados de buffer M4,
  largura de byte e comprimento 1..2^31-1 diretamente no descritor,
  sem política decimal/composição intermediária C.
- 143 (120): layout completo de entrada e saída de registros sobre
  a concessão do descritor, valida nomes e ordenação, resolve valores,
  rejeita duplicidade, largura incompatível e campo inexistente,
  calcula offsets, índices, tamanho e alinhamento. Retiradas as
  tabelas metadata/offsets e os laços C do caminho nativo de layout.
- 144 (19): valida identificadores gerais/locais através de byte grant;
  cj_before usa o plano 67 existente, sem laço C de comparação.

Com novas capacidades, graph.ailig = 887.344 bytes, 161.232 livres
sob o limite de 1 MiB. O perfil portátil permanece como referência.
Resolver em seguida as etapas restantes de materialização CIR e
serialização/efeitos freestanding, depois escopos/assinaturas.
Não declarar remoção por wrappers: a ligação ainda exige exatamente
layout_freestanding_source, layout_process_cir, layout_validate_tokens.
Gate integral e reprodução independente pendentes, sem benchmarks.
Evidência: bootstrap/native-compact-descriptors.txt.

## M10 — serialização nativa e materialização CIR de registros (2026-12-28)

Ações 145 (61 instruções), 146 (26), 148 (45), 149 (18):
o caminho nativo de formatação não interpreta mais templates byte a
byte nem converte números por laços C. AILIG materializa os bancos
471/511/727 (147 é o binding escalar), produz a agenda de fragmentos
delimitados, renderiza números unsigned em base 10/16, e decide e
executa a cópia recortada através de MOVE_BYTES V5. A mesma agenda
é reusada na medição/emissão. C ainda vincula argumentos va_list,
strings e destino, itera os pedidos e termina o buffer; não confundir
essa camada de efeitos restante com serialização plenamente autônoma.
O formato portátil de referência e o contrato de comprimento,
truncamento e terminador são preservados.

Ações 150 (96) e 151 (156): materializam nomes/tipos dos campos e
ids/argumentos de record.get/record.make diretamente dos nós packed
CIR e arena de strings para projeção. O plano exige a forma canônica
de nós e limita contagens, spans, larguras e sufixo ":value"; a
re-serialização integral continua obrigatória para conferir chaves,
discriminantes e hashes. Retirados os laços C de materialização
dessas listas e scan_fields do percurso nativo de registros CIR.
C ainda seleciona o descritor de função e os nós-raiz.

graph.ailig: 951.414 bytes (97.162 livres sob 1 MiB).
Próxima frente: materialização indexada dos demais descritores CIR e
argumentos de emissão, substituindo o binding va_list por um contrato
de fragmentos/argumentos delimitados. O word machine atual admite
oito grants e MOVE_BYTES usa ids imediatos; estudar extensão de
concessões indexadas ou um arena de argumentos sem ponteiros.
A auditoria de ligação permanece com os três imports C:
layout_freestanding_source, layout_process_cir, layout_validate_tokens.
Nenhum import declarado fechado; gate integral e reprodução
independente pendentes. Sem benchmarks.
Evidência: bootstrap/native-format-record-cir.txt.


## Arena indexada de argumentos e montagem AILIG (28/12/2026)

Ações 152 (23 instruções) e 153 (76): o plano 152 calcula offsets
e tamanho total de uma arena byte a partir dos comprimentos autorizados,
com limite de 128 MiB. O plano 153 percorre a agenda de 145, associa
os argumentos pelos pares offset/comprimento, confere todos os spans
mesmo quando a saída é truncada, processa escapes, comprimento lógico,
MOVE_BYTES e NUL final em uma execução V5. Usa seis grants; não exige
aumentar a ABI nem exportar ponteiros. O adaptador C consome va_list
uma única vez, vincula os valores do ABI e copia os argumentos para a
arena (1 KiB inline, região temporária maior se necessário). Emissão
dinâmica mede e escreve com a mesma arena; não repete conversões numéricas
nem chama uma máquina por fragmento. O percurso portátil permanece intacto.

Limite/decisão: arena implica uma cópia adicional dos argumentos e
mantém o binding va_list e a reserva externa C; ainda não é autonomia
do emissor. O limite interno da arena é superior ao documento CIR
de 64 MiB. O efeito em desempenho não foi medido.

Stage1 reconstruído do M9 real; 68 seletores anteriores e 5.497 PCs
idênticos, 1.102 comparações diferenciais, oráculos diretos, runtime,
composição, M4/M9, ownership e tokens raw passaram. O teste do adaptador
cobre arena inline/temporária, truncamento, capacidade zero e falha
do provedor sem vazamento. Graph 967.466 bytes (81.110 livres).
Evidência: bootstrap/native-format-argument-arena.txt.

Próxima frente: representar argumentos na origem como descritores
tipados (eliminar va_list), integrar reserva/append ao dono V5 e
materializar demais descritores CIR; depois substituir a orquestração
de análise, emissão e validação. Permanecem os três imports C
layout_freestanding_source, layout_process_cir, layout_validate_tokens;
a ligação sem scopes.c ainda falha. Gate integral e reprodução
independente pendentes; sem benchmarks.


## Descritores tipados e append de saída V5 (28/12/2026)

Ação 155 (48 instruções) valida a sequência de tags dos argumentos,
consumindo exatamente o contrato da agenda 145 (inclusive os dois
argumentos de %.*s). Produz triplas de efeito com índice do valor e
índice de precisão ou sentinela. Nenhum ponteiro entra na máquina.
Os emissores nativos escalar, freestanding e AMD64, e renderizações
fixas, agora vinculam descritores tipados via C11 _Generic e
compound literals, sem va_list na emissão nativa. O adaptador
verifica índices antes de aplicar efeitos de leitura/cópia; o
percurso portátil e a varargs do scanner de entrada permanecem.
A fachada de macros admite até 23 argumentos explícitos (mais
sentinela); não altera a linguagem AILIG nem sua ABI pública.

Ação 154 (89 instruções) valida a agenda e todos os spans em uma
primeira passagem, calcula o comprimento final, aplica a política
215/23 de crescimento ao dono V5 ou grant fixo e escreve na segunda
passagem dentro da mesma execução. Preserva prefixo e NUL, rejeita
insuficiência de grant emprestado/malformed antes de escrever, e
reflete o dono inclusive no erro do provedor. Retiradas chamadas
C separadas de medida, reserva e escrita na emissão dinâmica.
Não muda a ABI V5, não encobre os imports. A cópia de argumentos
para a arena e a coordenação superior continuam em C.

Stage1 M9 real; 70 seletores/5.604 PCs anteriores idênticos,
1.102 comparações diferenciais, oráculos de tags, dono retomável,
grant insuficiente, falha e efeitos, runtime, composição, M4/M9,
ownership e tokens raw passaram. Graph 989.289 bytes (59.287 livres).
Evidência: bootstrap/native-format-typed-append.txt.
Sem benchmarks; gate integral e reprodução independente pendentes.

Próxima frente: materializar os descritores restantes de CIR e
orquestrar análise/validação/emissão por efeitos tipados AILIG.
Preparar uma partição do graph caso o limite de 1 MiB impeça
novas migrações; não substituir o host C por um wrapper.
A ligação sem scopes.c ainda exige layout_freestanding_source,
layout_process_cir e layout_validate_tokens.


## Materialização vetorial de descritores CIR (28/12/2026)

Ação 156 (58 instruções): projeta um campo de texto de cada elemento
de array plano canônico, com span do elemento, posição do campo,
largura/limite de linhas e grants explícitos de nós, arena de strings
e destino. Confere contagem, spans, tamanho do destino, scalar e
comprimento/NUL. Reutilizada para parâmetros M4, nomes e hashes de
portas borrowed, operandos nomeados M4/borrowed e fontes das arestas
CFG. Retirados os laços C de extração campo a campo dessas listas.
A re-serialização completa continua obrigatória para conferir chaves,
discriminantes e demais campos não projetados.

Ação 157 (61 instruções): materializa literal escalar ou array de
literais diretamente dos bytes e offsets de nós, com saída u64
delimitada e regras 47/49 (159/98 são bindings). Elimina os laços
C de interpretação de dígitos e da lista de literais M4. Ação 158
(36 instruções): compara o hash de tipo de 64 bytes com os três
grants de hashes escalares registrados, incluindo ausência de
descritor. Retira o cursor C de comparação. Referência portátil
preservada; sem ampliação da ABI V5.

Stage1 M9 real, 72 seletores anteriores/5.749 PCs idênticos,
1.102 comparações diferenciais, oráculos de span/limite, literais
u32/u64/bool/overflow e hash, runtime, composição, M4/M9, ownership
e tokens raw aprovados. Evidência: bootstrap/native-cir-array-projection.txt.
O graph monolítico tinha 1.014.605 bytes, apenas 33.971 livres sob 1 MiB.

### M10 — partição estrutural dos seletores (28/12/2026)

Partição concluída em graph (127.720 bytes), graphplans (425.116) e
layoutplans (460.567). O maior módulo tem 588.009 bytes livres; o
limite de 1 MiB permanece. O registro explícito preserva os 75 IDs e
5.616 words gerados; auditoria comparou 5.916 PCs (incluindo fronteiras)
e 435 rotas de núcleo, lacunas, IDs altos e partições disjuntas.
O símbolo ailig_graph_main continua com o mesmo ABI, roteado por uma
tabela estática de bytes e tail jumps; o núcleo exporta ailig_graph_core.
O dispatcher é Assembly gerado, sem introduzir lógica C nem alterar o
contrato da VM. O registrador de módulos, o pin M9, a seed de desenvolvimento
e o rebuild já incluem os oito componentes. Seed M9 e seed de desenvolvimento
produziram objetos idênticos; o primeiro stage2 reproduziu o ELF stage1.
Evidência: bootstrap/native-selector-partition.txt.

### M10 — projeção estrutural do CIR escalar (28/12/2026)

A ação 160 (cirschemaprojectionplan) materializa os índices relativos
dos campos de uma subárvore em um vetor limitado, em uma única passagem
sobre os pares chave/valor. Compara o esquema exato contra o banco de
chaves, valida contagem, spans, limites e encerramento. O consumidor
só usa o vetor se a execução for concluída com sucesso. O caminho
portátil mantém o percurso independente de referência.

Validação escalar usa a projeção nos 17 esquemas: descritor e primitivo,
assinatura, portas/referências/literal, operação/chamada, terminadores,
interface/função/bloco/corpo/módulo vinculado. Identidade usa campos
projetados; validação e lowering AMD64 compartilham os descritores de
operações e terminadores. A seleção do esquema e os vínculos de
grants/serviços ainda ocorrem no adaptador C; não se trata de fechar
layout_process_cir. Layoutplans: 469.366 bytes, 579.210 livres.

Projeção validada em 1.156 cruzamentos de esquemas por modo;
75 seletores anteriores/5.916 PCs e 440 rotas preservados. O leitor
nativo da etapa anterior compilou o shard alterado, com CIR/objeto
idênticos ao caminho de desenvolvimento; o leitor novo reproduziu
CIR/ASM do shard. Runtime, composição, M4 e M9 passaram. O pin esperado é derivado
dessas saídas concordantes; a preparação fresca a partir do ZIP M9
exato não foi repetida porque o arquivo local disponível tem outro
digest. O gate integral continua pendente.
Evidência: bootstrap/native-cir-schema-projection.txt.

### M10 — classificação de nomes e assinaturas escalares (28/12/2026)

Três novos planos AILIG (161–163) materializam o mnemônico em quatro
words (três componentes e assinatura), classificam operação/terminador,
primitivo, rótulo ABI e referência, e validam/materializam arrays de
parâmetros primitivos diretamente no registro de 112 bytes. O plano
de assinatura usa a subárvore imutável, os bytes JSON canônicos e
máscara de tipos registrados; os campos de nome/length são zerados e
o vetor só é utilizado após sucesso. A classificação semântica
continua usando as regras AILIG existentes; C vincula efeitos e grants.
O banco de esquemas 791 também usa a expansão AILIG 146, eliminando
o laço de bytes C correspondente.

76 seletores anteriores/5.974 PCs e 443 rotas preservados. 3.392
descritores/receitas de mnemônicos, 256 casos de assinatura e 1.156
cruzamentos de esquemas aprovados em cada modo. 130 comparações CLI,
32 rejeições semânticas re-seladas e 640 mutações CIR diferenciais.
Runtime, composição, M4 e M9 aprovados. Layoutplans: 505.785 bytes,
542.791 livres. Objeto/ELF de desenvolvimento e nativo idênticos;
o novo leitor reproduziu CIR/ASM do shard. Evidência:
bootstrap/native-cir-mnemonic-signatures.txt.

Correção do impedimento anterior: o ZIP externo era um contêiner do
artefato, e não o pacote Linux propriamente dito. Seu ZIP interno
corresponde exatamente ao digest a05e6f03120328b1a7595fcf3bff577662966e3a4b8a4b5e8173137072c0b439.
A preparação fresca M9 passou e todos os hashes esperados foram
confirmados. ELF/objeto stage1 M9 idênticos aos caminhos nativo/dev;
oito módulos aceitos, ciclo rejeitado. O gate completo de dois
runs/stages ainda precisa terminar.

### M10 — portas nomeadas, escopos e referências (29/12/2026)

Seletores 164–166 em layoutplans: projeção de portas nomeadas diretamente
dos offsets e bytes CIR canônicos para registros de 112 bytes, com
identificador, ordem estrita, catálogo de hashes e extensão verificados;
materialização de slots densos a partir dos registros validados (tipo
semântico ou offset AMD64); resolução exata de referências em dois
escopos, com precedência local e fallback de parâmetro. O índice de
hash reutiliza a ação 29. O validador consome os registros publicados,
sem reler cada porta; a emissão AMD64 usa a mesma projeção e vinculação.
O C ainda fornece regiões, grants e coordenação de recursos; mantém-se
o caminho portátil independente. O grant vazio V5 deve ter largura 1.

96 casos de catálogo/ordem/extensão e 284 consultas por modo aprovados;
79 seletores anteriores/6.216 PCs e 446 rotas preservados. Runtime,
composição, M4/M9, 130 comparações CLI, 32 rejeições re-seladas
e 640 mutações CIR diferenciais aprovados. Layoutplans: 556.673 bytes, 491.903 livres. A preparação
M9 com o ZIP interno fixado e stage1 passou, objeto e ELF idênticos
ao desenvolvimento; o gate completo de dois runs não está concluído.
Evidência: bootstrap/native-cir-named-ports.txt.

### M10 — argumentos de chamadas/arestas e assinaturas de entrada (29/12/2026)

Ações 167–168: a primeira valida diretamente os bytes do array CIR
canônico, a numeração decimal exata de portas de chamada, o catálogo
de hashes e os tipos esperados, resolvendo as referências nos dois
escopos com precedência local. O host publica a aresta somente após
aprovação. A mesma ação, após validação semântica completa, materializa
pares tipados (slot de origem, destino AMD64) para chamadas e arestas;
a sequência de destinos usa as regras 743 e 759. A segunda ação compara
as fatias de parâmetros da assinatura da função e do bloco de entrada.
O C fornece grants, capacidade, publicação e despacho de emissão; o
caminho portátil continua como oráculo separado. Nenhuma nova ABI.

26 casos diferenciais de argumentos/assinaturas por modo, incluindo
128 argumentos, portas não canônicas, precedência local, catálogo e
tipos incompatíveis; quatro schedules de emissão vazios/128 argumentos
com guarda de saída. Chamada real de oito argumentos e desvio:
ASM idêntico ao leitor anterior; injeções de falha de alocação incluídas.
82 seletores anteriores/6.553 PCs e 448 rotas preservados. Runtime,
composição, M4/M9, 130 comparações CLI, 32 rejeições re-seladas e
640 mutações CIR diferenciais passaram.
Layoutplans: 608.156 bytes, 440.420 livres. M9 fixado: stage1 byte a byte
idêntico ao dev, oito módulos aceitos e ciclo rejeitado; gate integral
de dois runs ainda pendente. Evidência: bootstrap/native-cir-arguments.txt.

### M10 — índices coletivos, frames e exportações (29/12/2026)

Ações 169–171: 169 projeta arrays homogêneos de objetos CIR em linhas
densas de offsets com esquema exato, extensão, ordem estrita e
identificadores opcionais verificados. Catálogo de tipos, declarações
de funções, corpos e blocos consomem as linhas; validação e AMD64
reutilizam os campos projetados. 170 materializa slots de nomes dos
blocos e bases cumulativas do frame; o host publica o índice de hash
existente após sucesso. 171 valida o cursor de seleção das exportações
e consumo integral da lista de entradas, preservando a regra anterior
que admite exportação declarada mas não selecionada. C mantém digest,
publicação de registros, recursos e despacho dos efeitos.

9 casos de esquema/ordem, 2 schedules de frame e 8 schedules de
exportação por modo; 84 seletores/6.893 PCs e 451 rotas preservados.
130 comparações CLI, 32 rejeições re-seladas, 640 mutações CIR,
runtime, composição, M4/M9 e falhas de alocação passaram.
Layoutplans 650.985 bytes, 397.591 livres. M9 fixado e stage1
idêntico ao dev, oito módulos aceitos e ciclo rejeitado.
Evidência: bootstrap/native-cir-collective-indexes.txt.

Impedimento operacional resolvido: a execução longa anterior chegou
ao stage3 enquanto a árvore era editada, produzindo um shard
diferente do pin da revisão anterior. Não é prova de divergência
em fontes idênticas. from_m9.sh/rebuild.sh agora copiam o fechamento
dos fontes em diretório isolado, confirmam o manifesto SHA-256
antes/depois da cópia e executam ali. Teste de isolamento passou;
o novo gate isolado fez stage1 idêntico. Dois runs completos pendentes.

## M10 — receitas coletivas de operações e terminadores (29/12/2026)

A ação 172 projeta coletivamente arrays mistos de operações e
terminadores CIR em linhas de offsets relativos com esquema exato;
173 verifica campos, identificadores, vazio de efeitos, tipo de
resultado e coerência do esquema com a receita, produzindo receitas
semântica e AMD64 e tag de resultado. Validação e emissão usam esse
mesmo pipeline; o caminho C portátil permanece oráculo independente.
Os efeitos semânticos são executados na ordem original.
17 casos diretos por modo, 87 seletores/7.179 PCs e 453 rotas
preservados; 130 comparações CLI e 32 rejeições re-seladas,
runtime, composição, M4/M9 e falhas de alocação passaram.
Layoutplans 719.182 bytes, 329.394 livres. M9 fixado, stage1
isolado idêntico ao dev; oito módulos aceitos e ciclo rejeitado.
Evidência: bootstrap/native-cir-collective-recipes.txt.

## M10 — efeitos escalares retomáveis e escopos locais (29/12/2026)

174 constrói diretamente em AILIG um índice privado dos nomes locais
com sentinela UNBOUND, detecção de duplicatas, limite de nomes e colisão
da referência param:value. 175 controla cursor, receita, pedido e
resposta tipados e publicação de tipo em ordem; uma referência futura
ou à própria operação não pode resolver antes da validação. Não há
callback de ponteiro bruto. 176 valida os operandos nomeados e referências
de retorno/desvio com hashes e resolução nos escopos; 177 valida o
literal, porta, hash de tipo, sufixo do mnemonic e faixa numérica.
O C portátil continua como caminho independente. O host ainda oferece
alocação, encaminhamento da chamada/aresta, publicação CSR e coordenação
de nível superior; não houve eliminação de import.

9 casos de índices/continuação e 33 de efeitos escalares; 37 rejeições
re-seladas (incluindo antecipação, autorreferência e duplicatas), 130
comparações CLI, 640 mutações CIR diferenciais, runtime, composição,
M4/M9 e falhas de alocação passaram.
89 seletores/7.632 PCs e 457 rotas preservados. Layoutplans 820.690 bytes,
227.886 livres. M9 fixado; stage1 isolado aceitou oito módulos e rejeitou
o ciclo; CIR de lexeme idêntico ao pin. No gate anterior (172–173),
stage2 e stage3 do primeiro run já produziram ELF idêntico ao stage1.
Evidência: bootstrap/native-cir-scalar-effects.txt.

## M10 — destinos, CSR e reutilização do grafo AMD64 (29/12/2026)

178 resolve o destino CIR uma única vez e valida ID, aridade, resultado
e limites da assinatura; a entrada de corpo e as arestas usam índices
numéricos. 179 valida lotes de arestas, amplia a arena de bytes adotada
via V5, preenche linhas CSR e publica cursor/contagem só após sucesso.
180 aloca e publica o vetor exato de offsets por grant V3. A implementação
serve tanto aos grafos do fonte quanto do CIR. O C fornece o provedor
de memória e a vida útil dos donos, não o algoritmo de crescimento.
181 reutiliza os destinos de chamadas do CSR sem nova busca por nome
e materializa coletivamente offsets de símbolos locais AMD64, sem
scope_put individual. O caminho C portátil independente foi preservado.

519 casos de destino/assinatura, 51 etapas CSR, 8 schedules AMD64 e
4 casos de falha/retry em cada modo. 93 seletores/8.305 PCs e 461 rotas
preservados; 130 CLI, 37 rejeições re-seladas, 640 mutações CIR,
runtime, composição, M4/M9 e injeção de falhas passaram. Layoutplans 856.674 bytes, 191.902
livres. M9 fixado, stage1 isolado aceitou oito módulos e rejeitou ciclo;
CIR/ASM de lexeme idênticos ao pin. Comparação independente local
confirmou os artefatos dos quatro stages 2/3 de 172–173 idênticos ao
stage1/pin e os dois stages do run1 de 174–177 também idênticos;
o gate integral da revisão atual permanece em andamento. Evidência:
bootstrap/native-cir-csr-publication.txt.

Próxima frente: registro de declarações/assinaturas e seus donos
de arenas, reaproveitamento dos índices CFG de blocos na emissão,
e a coordenação superior dos corpos e rotas freestanding. A ligação
sem scopes.c continua exigindo layout_freestanding_source,
layout_process_cir e layout_validate_tokens; nenhum import fechado.
Gate isolado integral de dois runs e reprodução independente por
terceiros pendentes. Sem benchmarks.

## M10 — arenas de declarações e CFG verificado na emissão (29/12/2026)

182 valida previamente os registros de parâmetros, calcula o novo
limite lógico, amplia a arena adotada via V5 e copia bytes em lote.
Uma fatia emprestada da própria arena é representada por índice,
não por ponteiro mantido durante o resize. 183 usa a arena adotada
de assinaturas para crescer, empacotar a faixa e escrever a nova
linha de 16 bytes. O C publica a inserção no índice de nomes e a
contagem de parâmetros somente depois das duas etapas; falhas
permitem retry preservando o prefixo publicado. A API portátil C
permanece independente.

184 calcula coletivamente as bases de frame AMD64 a partir das
linhas verificadas, sem materializar um segundo índice de nomes.
185 verifica a cardinalidade do terminador e extrai os IDs dos
destinos do CSR validado, sem lookup textual. A emissão conserva
somente os offsets, dono das arestas e ID de entrada de cada corpo
até o fim; validação sem emissão não conserva os CFGs. A troca
evita reconstrução mas aumenta a duração de vida dos grafos
compactos durante emissão; não há medição de desempenho.

257 inserções, 257 consultas, 257 duplicatas, 44 cópias internas
com crescimento, 3 rejeições, 4 falhas/retry em cada modo, 2
schedules de frame e 10 casos CFG. 130 comparações CLI idênticas,
37 rejeições re-seladas e 640 mutações CIR; runtime, composição,
M4/M9 passaram. 97 seletores/8.544 PCs preservados e 465 rotas de dispatch.
Stage1 isolado aceita oito módulos e rejeita um ciclo.
Layoutplans 887.395 bytes, 161.181 livres. Evidência:
bootstrap/native-declaration-arenas-cfg.txt.

Próxima frente: levar a coordenação de publicação de múltiplos
donos e os efeitos superiores de corpos e rotas freestanding
para AILIG. V5 adota apenas um dono por execução; o commit lógico
entre arenas e índice ainda é coordenado pelo C. Avaliar
continuações com grants e estados explícitos, ou contrato de
múltiplos donos se indispensável, sem esconder C em wrappers.
Persistem layout_freestanding_source, layout_process_cir e
layout_validate_tokens, confirmados pela tentativa de ligação
sem scopes.c. Gate isolado integral de dois runs e reprodução
independente por terceiros pendentes. Sem benchmarks.

## M10 — múltiplos donos V6 e publicação integral de registros (29/12/2026)

Superada a limitação de adoção de um único dono por execução: V6
estende o runtime experimental AMD64, sem novos opcodes. Adota até
oito donos de bytes explicitamente autorizados, com máscaras e
descritores por slot. Antes de alterar qualquer dono, verifica todas
as extensões, empréstimos, sobreposições e estruturas de controle.
Devolve todos os donos selecionados em HALT, falta de fuel, entrada
inválida ou falha de alocação; não promete rollback de byte/resize.
PUBLISH de V3/V5 permanece separado; V6 usa HALT.

186 encadeia as etapas de parâmetros e assinaturas em uma execução.
187 realiza a alocação das novas tabelas densas e buckets, cópia,
inserção e rehash coletivo, mantendo as antigas até confirmação.
188 integra as quatro arenas com V6, calcula faixa e nome, prepara
o índice de destino e devolve o efeito final: trocar as duas tabelas
novas, ou publicar um bucket quando já existe capacidade. Falha
preserva o prefixo lógico visível e permite retry. C mantém o
adaptador de grants, verificação inicial via seletor de lookup e
commit/lifetime dos ponteiros; sem nova busca, alocação ou decisão
semântica entre os estágios de publicação. O C portátil permanece
independente. O crescimento do índice pode manter duas tabelas
temporariamente vivas; não medimos impacto de memória/desempenho.

Testes V6: 12 rejeições de preflight, falha da segunda alocação,
fuel, publicação inválida, release e dois traps de provedor
sobrepondo outros donos/descritores. 257 inserções/consultas/
duplicatas, 44 cópias internas, 4 falhas/retry de declaração em
cada modo, runtime, composição e M4/M9 passaram. 130 comparações
CLI, 37 rejeições re-seladas e 640 mutações CIR passaram.
101 seletores e 8.747 PCs
preservados; 468 rotas. Layoutplans 954.994 bytes, 93.582 livres.
Stage1 isolado aceitou oito módulos e rejeitou ciclo. Evidência:
bootstrap/native-v6-declaration-publication.txt.

Próxima frente: migrar a coordenação superior de corpos, ciclo de
vida dos layouts e dos documentos CIR e rotas freestanding para
planos AILIG. O limite V5 não impede mais essa frente, mas não
equivale a autonomia do compilador. Antecipar nova partição de
seletores antes do limite de 1 MiB. A tentativa de ligação sem
scopes.c ainda exige layout_freestanding_source, layout_process_cir,
layout_validate_tokens. Gate integral de dois runs e reprodução
independente por terceiros pendentes. Sem benchmarks.

## Fechamento

O gate de composição das fixtures de memória agora é integralmente
aceito; isso não equivale à autonomia do compilador. Ampliar os contratos para materialização de registros, tabelas/DFS
(layout_validate_tokens), árvore JSON/validação/emissão
(layout_process_cir) e análise/emissão freestanding (layout_freestanding_source).
Remover cada import somente quando a ligação sem scopes.c comprovar
o percurso integral; sem wrappers que meramente escondam C.
Sem benchmarks durante esta fase.


## M10 — partição de controle e coordenação superior (2026-12-29)

A terceira partição `bootstrap/controlplans.ailig` recebe os seletores
160–190; `graphplans` (425.116 bytes), `layoutplans` (460.567 bytes)
e `controlplans` (507.601 bytes) ficam abaixo de 1 MiB.
O dispatch, catálogo de exports (15), preparação M9 e reprodução a
nove módulos acompanham a partição. Todos os 104 seletores anteriores
mantêm as 9.194 palavras/PCs auditados e 470 casos de roteamento passam.

O plano 189 publica por V3 a sequência completa de efeitos de corpo
(declarar portas, validar assinatura de entrada, validar blocos, fechar
grafo) e de módulo ligado (validar corpos, fechar grafo). O plano 190
controla a progressão token → decode → módulo → CIR → revalidação,
incluindo mapeamento de falhas e revogação da saída. C executa os
efeitos tipados e conserva as responsabilidades de aquisição/liberação
dos donos; a implementação portátil continua independente. A lista
de controle possui custo de memória adicional proporcional ao número
de linhas; não há avaliação de desempenho nesta fase.

258 oráculos de cronograma e 84 transições, preflight/rejeição/falha
de alocação, M4/M9, testes de composição e de propriedade passaram.
Stage1 isolado validou nove módulos e rejeitou um ciclo. Evidência:
`bootstrap/native-upper-control.txt`.

Próximo: continuar o ciclo de vida de layout/documento CIR, reutilizar
projeções e índices já validados na emissão, migrar as rotas
freestanding e materializar efeitos ainda em C. Continuam os três
imports de host: `layout_freestanding_source`, `layout_process_cir`,
`layout_validate_tokens`. Não declarar autonomia até ligação sem
scopes.c, gate integral reproduzido e reprodução independente por
terceiros. Sem benchmarks; otimização sistemática após a migração.


## M10 — ciclo de vida dos documentos e reutilização verificada (2026-12-29)

Os seletores 191–194 transferem quatro responsabilidades adicionais:
191 controla parse/roteamento/validação/emissão de documento CIR, com
status terminal exato; 192 controla a execução freestanding, igualdade
canônica e autorização de publicação; 193 percorre descritores de tipos
de memória diretamente nos nós imutáveis, resolvendo o hash em u64,
bool ou ref; 194 seleciona o caminho borrowed de CIR, inclusive pela
sequência de operações. O C vincula grants, executa efeitos tipados e
garante liberação em todas as saídas. A referência portátil permanece
independente; hashes de tipo na rota nativa precisam de 64 caracteres.

Na emissão escalar, o documento entrega os índices de corpos/blocos,
projeções de interface, donos de assinaturas/parâmetros e receitas
de operações/terminadores produzidos pela validação. Não há nova
projeção 164/169/172/173; a instrumentação funcional confirma contagens
iguais nas duas rotas. As receitas são privadas e mutáveis somente na
redução AMD64; cada conjunto é liberado ao fim da emissão do corpo,
e os conjuntos restantes em qualquer falha. Validação sem emissão
não retém esses donos. A retenção pode aumentar memória de pico;
não foi realizado benchmark de tempo ou memória.

A partição controlplans usa 589.336 bytes, abaixo de 1 MiB. A auditoria
preservou 106 seletores e 9.280 PCs; 474 casos de roteamento passaram.
756 transições de documentos, oito programas freestanding, 320
combinações de metadados em cada implementação e testes de falha de
alocação passaram. Stage1 isolado validou nove módulos e rejeitou ciclo.
Evidência: `bootstrap/native-document-lifecycle.txt`.

Próxima frente: migrar o conteúdo dos efeitos de decode/extract/check
e materialização dos perfis freestanding (borrowed_decode, m4_decode,
r_decode e equivalentes de fonte), e ciclo de vida/efeitos de layout
escalar; consolidar donos e publicação sem esconder C em wrappers.
Continuam `layout_freestanding_source`, `layout_process_cir` e
`layout_validate_tokens` na ligação sem scopes.c. Não há fechamento
do M10, gate integral da revisão nem reprodução independente de terceiros.

## M10 — projeção nativa de operações, assinaturas e terminadores

Seis seletores AILIG passam a materializar diretamente operações (195),
busca de função e tipo de retorno (196–197), catálogo de tipos (198),
layout da assinatura (200) e terminadores (201). A travessia imutável
desses descritores deixa o caminho C nativo; o adaptador ainda concede
regiões, liga efeitos numéricos e publica os resultados após sucesso.
A referência portátil permanece independente. A quarta partição,
`bootstrap/decodeplans.ailig` (398.227 bytes), separa o novo conteúdo sem
alterar os 110 seletores anteriores. O gerador agora rejeita rótulos
duplicados (corrigido um salto de projeção de terminador).

Stage1 isolado: dez módulos válidos e um ciclo rejeitado; M4/M9 com CIR
e assembly idênticos; 27 novos oráculos de decodificação, 130 comparações
CLI, 37 rejeições semânticas reassinadas, 640 CIR malformados,
composição, falhas de alocação e roteamento de seletores passaram.
Evidência: `bootstrap/native-memory-decode.txt`. Sem benchmarks.

Continuam as três importações diretas do host C:
`layout_freestanding_source`, `layout_process_cir` e
`layout_validate_tokens`. Próxima frente: materializar corpos/blocos
e respectivas capacidades/efeitos, avançar sobre extração de fonte,
semântica/emissão e ciclo de vida de layout escalar. Não substituir
implementações C por meros wrappers. O gate integral desta revisão e a
reprodução independente por terceiros seguem requisitos de fechamento.

## M10 — hierarquia freestanding e terminadores de fonte

Seletores 202–203 geram linhas privadas de efeitos de 96 bytes para
todo o vetor de corpos ou blocos: nome, offsets relativos dos filhos,
aridade e quantidade de operações. Perfis escalar, borrowed e record
passam a consumir essas linhas no caminho nativo, sem percorrer objetos
JSON no laço C; o host ainda vincula os grants, aloca os blocos e aplica
efeitos. O seletor 204 materializa diretamente da linha-fonte canônica
return/jump/branch, incluindo condição, destinos e argumentos. O
adaptador genérico scan_fields mantém seus oráculos, mas não é mais
chamado pelo fluxo nativo de produção. A referência portátil continua
independente. Inicialização de vetores privados usa a operação de
memória do próprio host, evitando uma importação implícita de libc.

Decodeplans agora tem 600.533 bytes; 116 seletores anteriores preservados
(12.449 PCs/487 rotas). Stage1 isolado: dez módulos aceitos e ciclo
rejeitado. M4/M9 mantiveram CIR e assembly idênticos. 17 novos oráculos
cobrem hierarquia e terminadores da fonte. Runtime, composição, falhas
de alocação e arena passaram; corrigidas declarações/grants do teste
isolado de arena, com oráculos de banco e delimitadores. Evidência:
`bootstrap/native-memory-hierarchy.txt`. Sem benchmarks.

Próxima frente: substituir a montagem de metadados semânticos de
borrowed_type_block, os efeitos de materialização/emissão e o ciclo de
vida de layout escalar, realizando a migração do conteúdo dos efeitos,
não apenas da interface. Continuam os três imports diretos:
`layout_freestanding_source`, `layout_process_cir`,
`layout_validate_tokens`. Gate integral e reprodução independente
permanecem requisitos de fechamento do M10.

## M10 — resolução semântica coletiva e metadados de empréstimo

Seletores 205–209: resolução de identidade e operandos SSA por bloco
inteiro (inclusive escalares e bytes), classificação de operações
borrowed, resolução de assinaturas/chamadas, montagem de metadados
semânticos, publicação de ordinais de alocação, preparação dos efeitos
de empréstimo e publicação de identidades de liberação. A ligação das
assinaturas de entradas não contíguas é feita uma vez por módulo.
O host C continua fornecendo regiões, donos e efeitos de alocação;
não decide os novos metadados por operação. A referência portátil
permanece independente. O seletor 205 usa pesquisa limitada por bloco;
otimização de desempenho é posterior à migração.

Decodeplans: 676.178 bytes; 119 seletores anteriores preservados,
13.783 PCs e 492 rotas. Stage1 isolado aceitou dez módulos e rejeitou
um ciclo. M4/M9 mantiveram CIR e assembly idênticos; runtime,
composição, 145 comparações CLI de memória/records, 37 rejeições
semânticas reassinadas, 640 CIR malformados e falhas de alocação
passaram. Evidência: `bootstrap/native-memory-semantic.txt`.
Sem benchmarks.

Continuam `layout_freestanding_source`, `layout_process_cir` e
`layout_validate_tokens` na ligação sem scopes.c. Próxima frente:
migrar a classificação/metadados restantes de m4_check/byte_check,
resolução de terminadores/portas e materialização/emissão, e o ciclo
de vida de layout escalar. Gate integral da revisão e reprodução
independente por terceiros continuam requisitos de fechamento do M10.

## M10 — metadados escalares/bytes e emissão direta de linhas

Seletores 210–213: classificação e metadados escalares/bytes por bloco;
projeção dos formatos canônicos de operação; escalonamento AMD64 dos
perfis de memória e borrowed diretamente sobre as linhas validadas,
sem os dois vetores transitórios de classificação. O host C concede
regiões limitadas, vincula os efeitos e fragmentos de texto; o perfil
portátil independente foi conservado. Não foram introduzidos wrappers
para substituir nominalmente as dependências diretas.

Decodeplans: 721.365 bytes (abaixo de 1 MiB). Os 124 seletores
anteriores preservaram 14.283 PCs e 496 rotas. Stage1 isolado aceitou dez
módulos e rejeitou um ciclo. M4/M9 mantiveram CIR e assembly idênticos;
145 comparações CLI, 37 rejeições semânticas reassinadas, 640 CIR
malformados, composição e os novos oráculos de projeção passaram.
Evidência: `bootstrap/native-memory-emission.txt`. Sem benchmarks.

Continuam `layout_freestanding_source`, `layout_process_cir` e
`layout_validate_tokens` na ligação sem scopes.c. Próxima frente:
resolução de terminadores/portas, montagem de argumentos de emissão e
ciclo de vida do layout escalar; substituir os efeitos de coordenação
restantes antes de retirar as três entradas. Gate integral de dois
runs e reprodução independente por terceiros continuam requisitos
de fechamento do M10.

## M10 — referências dos terminadores e argumentos AMD64

Seletores 214–217: resolução coletiva das referências SSA dos
terminadores (incluindo predicado e retorno tipados), identidade do
destino e validação das portas/loans distintos, escalonamento de saltos
diretamente das linhas validadas e argumentos de emissão escalar
embutidos no próprio pedido AMD64. A concessão de memória é calculada
e validada uma vez por operação quando necessária; não se cria um
vetor adicional de argumentos. O host vincula o resultado validado e
os efeitos de texto. O perfil portátil permanece independente.

A primeira tentativa de escrita direta da identidade do destino foi
rejeitada pela máquina por sobreposição da região da aresta com o
catálogo dos blocos. A correção conserva ambas como leitura e devolve
a identidade validada ao adaptador, sem relaxar o contrato de grants.

Decodeplans: 792.144 bytes (abaixo de 1 MiB). 128 seletores anteriores,
14.584 PCs e 500 rotas preservados/verificados. Stage1 isolado aceitou
dez módulos e rejeitou um ciclo. CIR/assembly M4/M9 permaneceram
idênticos; testes de runtime, composição, oráculos de referências,
portas e argumentos de emissão e falhas de alocação passaram.
145 comparações CLI, 37 rejeições semânticas reassinadas e 640 CIR
malformados também passaram. Evidência: `bootstrap/native-memory-terms-args.txt`. Sem benchmarks.

Continuam `layout_freestanding_source`, `layout_process_cir` e
`layout_validate_tokens` na ligação sem scopes.c; não substituímos
as dependências por wrappers. A próxima frente é a migração efetiva
do ciclo de vida do layout escalar (propriedade de tabelas, concessões
e transições de criação/publicação/revogação/liberação), além dos
efeitos materiais restantes de documentos e emissão. Gate integral
de dois runs e reprodução independente continuam requisitos de
fechamento do M10.

## M10 — ciclo de vida do layout escalar e assinaturas

Seletores 218–221: indexação, criação das linhas e projeção dos
metadados em uma execução V6, com três donos de byte explícitos;
liberação coletiva dos donos do layout (incluindo eventos); cálculo,
crescimento quando necessário e preenchimento dos eventos em uma
execução V5 com reaproveitamento do dono; reconhecimento de assinatura
e materialização exata de parâmetros em uma execução V5, com limpeza
automática do descritor privado. O host apenas vincula os offsets às
views de ponteiros e publica os registros aceitos. O caminho portátil
de cópia permanece independente. Não houve troca nominal das três
dependências por wrappers.

O plano V6 devolve inclusive donos parcialmente alocados quando o
provider falha, e o plano de liberação os consome sem publicar views
inválidas. Os testes verificam igualdade byte a byte com os planos
23/39/40, reaproveitamento da região de eventos e igualdade das
assinaturas (incluindo falhas nos providers). Nenhum ponteiro entra
nos registradores AILIG.

Decodeplans: 882.016 bytes (abaixo de 1 MiB). 132 seletores anteriores,
15.054 PCs e 504 rotas verificados. Stage1 isolado: dez módulos
aceitos, ciclo rejeitado. M4/M9 idênticos; runtime, composição,
512 oráculos de layouts, 256 de eventos, 192 de assinaturas e falhas
de alocação passaram. 165 comparações CLI, 96 mutações de fonte,
37 rejeições semânticas reassinadas e 640 CIR malformados passaram.
Evidência: `bootstrap/native-token-layout.txt`.
Sem benchmarks.

Continuam `layout_freestanding_source`, `layout_process_cir`
e `layout_validate_tokens` na ligação sem scopes.c. O restante
envolve o ciclo de vida dos registros de funções/blocos/escopos e os
efeitos materiais da validação de corpos e publicação de documentos.
O gate integral de dois runs e a reprodução independente ainda são
requisitos do fechamento do M10.

## M10 — ciclo de vida nativo de escopos e registros (2026-12-30)

Os seletores AILIG 222–224 substituem decisões materiais do host:
222 pesquisa, resolve duplicatas, solicita crescimento ou grava e publica
o símbolo no mesmo plano V5; 223 adota os dois donos de CSR em V6,
valida alvos, reserva offsets/arestas e publica os cursores;
224 reserva a lista de chamadas pendentes e escreve o alvo em V5.
O crescimento integral de símbolos continua no seletor 187.
Escopos e registros mantêm descritores explícitos; o plano 219 libera
coletivamente os donos. A transferência de CFG validado para emissão
AMD64 também transfere o dono de offsets, sem liberar a view em uso.
A rota portátil permanece independente.

A compilação isolada a partir do M9 passou. Os 136 seletores anteriores
(15.651 PCs/palavras e 507 rotas) preservam o contrato; decodeplans tem
913.530 bytes (limite de 1 MiB). Os testes diretos incluem 96 oráculos
de inserção/duplicata/capacidade e falhas/retries de CSR e chamadas.
Os testes de publicação/ownership cobrem também CIR com múltiplos
blocos, incluindo 124 falhas na saída própria e 120 na emprestada.
Runtime, composição, M4/M9 e 842 casos diferenciais (165 CLI,
37 CIR semânticos reassinados e 640 CIR malformados) passaram.
Evidência: `bootstrap/native-record-lifecycle.txt`. Sem benchmarks.

As três importações diretas continuam: `layout_freestanding_source`,
`layout_process_cir` e `layout_validate_tokens`. Próximo trabalho:
migrar a construção coletiva dos índices de escopos a partir de
projeções/assinaturas, reduzir as continuações de validação de corpos
e os efeitos de publicação de documentos. O gate integral de dois runs
e reprodução independente seguem pendentes; não declarar M10 fechado.

## M10 — escopos e parâmetros coletivos (2026-12-30)

Seletores 225–228: materialização e hash dos parâmetros em dois donos
V6; predeclaração de IDs locais e resolução de `value` reservado no
mesmo plano V6; materialização de portas nomeadas e assinaturas
primitivas em workspace V5 mantido pelo documento. O caminho nativo
não constrói mais tabelas ou escolhe crescimento dos escopos em C,
nem faz a reserva separada do workspace de parâmetros. O emissor
continua consumindo o CFG validado; a rotina de frame/index anterior
é apenas referência portátil e de testes.

O aumento de decodeplans a 1.001.529 bytes revelou proximidade do
limite de fonte de 1 MiB. A quinta partição `lifecycleplans` recebe
seletores 218–228, com registro de despacho e ABI de exportação
atualizados. Decodeplans: 792.144 bytes; lifecycleplans: 209.611 bytes.
A preparação M9, os scripts de reconstrução de 11 componentes e o
adaptador portátil incluem o novo módulo. Auditoria comprovou 143 seletores idênticos
(16.443 palavras/PCs, 511 rotas); os 139 anteriores também foram
comparados antes da partição.

Testes incluem 192 oráculos de escopo de parâmetros, 18 de escopo
local com falhas/retry, 128 casos de workspace de assinaturas,
96 de portas nomeadas e 10 continuações de IDs locais. Os descritores
de memória retornam vazios ou vivos conforme o contrato, e não há
publicação parcial. Runtime, composição, M4/M9 e 842 casos diferenciais
(165 CLI, 37 CIR semânticos, 640 malformados) passaram no reader final.
CIR e assembly do novo módulo foram idênticos aos do M9 fixado.
Evidência: `bootstrap/native-collective-scopes.txt`.
Sem benchmarks. O gate integral de dois runs e reprodução independente
seguem pendentes.

Ainda há três importações diretas: `layout_freestanding_source`,
`layout_process_cir`, `layout_validate_tokens`. Próximo trabalho:
reduzir os efeitos e continuações da validação de corpos (declaração,
sequências, arestas e publicação), depois o ciclo do documento.


## M10 — projeções e efeitos de corpos com propriedade AILIG

Seletores 229–231: a projeção de operações/terminadores e seus planos de
lowering passa a uma transação V6, com dois proprietários transferidos
somente após validação; arrays ordenados de objetos usam uma transação
V5 que reserva e materializa suas linhas; resolução tipada de operandos,
mnemônico e efeito escalar passam a uma decisão única em AILIG.
O C preserva somente a adaptação de grants, capacidades físicas, bindings
fixos e publicação dos proprietários validados nesses caminhos. Os planos
anteriores preservam compatibilidade e servem como controles. A variante
portátil mantém implementação independente.

Validação: 609 casos diferenciais de efeito escalar, 842 casos diferenciais
CLI/CIR, falhas de alocação M4/aggregate/heap, runtime, composição e M4/M9.
143 seletores anteriores preservados (16.443 palavras/PCs); 514 casos de
roteamento. Stage1 isolado aceitou 11 módulos e rejeitou 1 ciclo.
O shard lifecycleplans contém 368.419 bytes. Evidência:
`bootstrap/native-body-effects.txt`. Sem benchmarks; gate integral de dois
runs e reprodução independente ainda pendentes.

As importações diretas `layout_freestanding_source`,
`layout_process_cir`, `layout_validate_tokens` permanecem. Próxima
migração: combinar validação da assinatura de entrada, resolução dos alvos,
argumentos e publicação de arestas, respeitando a fronteira de oito grants;
em seguida ciclo do documento. Não substituir dependências por wrappers.


## M10 — assinaturas vinculadas e publicação atômica de arestas

Seletores 232–234. A resolução de entrada compara o contrato de parâmetros
e só retorna o ID após concordância. Para chamadas e saltos, a resolução
canônica produz o registro verificado; uma continuação AILIG recebe a arena
integral, os escopos e o catálogo fixo de hashes/registro, verifica
aridade, tipo, extensão e posição, e retorna ID+1 apenas no sucesso.
O host não recorta a arena de parâmetros do alvo. A fronteira de oito
grants é respeitada sem copiar arenas completas. O catálogo é apenas
adaptação fixa da saída verificada do seletor 178. O seletor 234
combina os efeitos 67/68 do desvio em uma solicitação; o adaptador
valida ambos os destinos e publica juntos via CSR V6, sem aresta parcial
se o segundo destino for inválido. Os seletores anteriores permanecem
compatíveis e o caminho portátil é independente.

Validação funcional: 324 casos de acordo do alvo de entrada, 117 de
argumentos vinculados, publicação atômica e rejeição da continuação
malformada, 227 comparações de efeitos, 842 diferenciais CLI/CIR,
146 seletores anteriores (17.493 palavras/PCs; 517 rotas).
O shard lifecycleplans contém 451.607 bytes. Evidência:
`bootstrap/native-bound-edges.txt`. O gate integral e benchmarks foram
adiados conforme decisão do usuário; reprodução independente pendente.

Ainda existem três importações diretas do host C:
`layout_freestanding_source`, `layout_process_cir` e
`layout_validate_tokens`. Próximo trabalho: materializar escopos de
parâmetros a partir das arenas integrais de assinaturas e migrar
efeitos do ciclo de documento, inclusive propriedade/limpeza e
publicação. Não substituir dependências por wrappers.


## M10 — arenas de assinatura e propriedade do documento

Seletores 235–238. A materialização dos escopos de parâmetros para
validação e assembly consome diretamente o catálogo de assinaturas e
a arena integral de parâmetros, valida o índice/intervalo/aridade e
adota os dois proprietários V6. A verificação do bloco de entrada
também lê ambos os catálogos integrais. O seletor 237 determina a
classificação CIR (esquema, perfil, presença de null) e a extensão
consumida no próprio plano de continuação, sem consultas C intermediárias.
O seletor 238 reserva coletivamente a sequência de efeitos e a tabela
retida de funções/blocos; os descritores são preservados até o consumo
e liberados depois dos proprietários internos, sem publicação parcial.
O adaptador só fornece os grants, dimensões ABI e efeitos físicos.
O caminho portátil permanece independente.

Validação: 387 acordos de entrada em duas arenas; 30 materializações
semânticas/AMD64 a partir de registros, seis rejeições e retry;
38 classificações/extensões de documentos, 23 casos de propriedade
da sequência/tabela; 227 comparações dirigidas de efeitos; 124/120
falhas de saída owned/borrowed e 191 falhas da arena de tokens;
M4/M9 com CIR/assembly e execução compatíveis. 842 diferenciais no
candidato anterior à restauração da ordem exata do seletor legado 232
(fora da rota de produção); no artefato final, auditoria de 149
seletores anteriores (18.043 palavras/PCs e 521 rotas) e testes
funcionais acima passaram. Shard lifecycleplans: 529.626 bytes.
Evidência: `bootstrap/native-arena-document.txt`.

As três importações diretas `layout_freestanding_source`,
`layout_process_cir`, `layout_validate_tokens` permanecem.
Próximo trabalho: migrar a identidade canônica e vínculo do corpo
ao catálogo, os efeitos de publicação do documento/token e os
adaptadores de saída, sem substituir dependências por wrappers.
Gate integral e benchmarks adiados; reprodução independente pendente.

### M10 — identidade canônica e vinculação de corpos (2026-12-30)

Seletores 239–241: a projeção de identidade verifica o esquema, o campo
readonly, os limites e a omissão canônica do hash, e compara o digest
com os bytes esperados; a projeção de corpo verifica a igualdade exata
da interface e a entrada no catálogo; a marcação de assinatura faz a
consulta indexada e publica a contagem distinta de referências.
Operação genérica V6 EQUAL_BYTES (25): comparação de regiões de bytes
com limites e combustível verificados, sem escrita e sem callbacks.
A versão portátil mantém as referências independentes. O C ainda
liga as regiões físicas e orquestra o SHA-256 e a publicação geral.
Foram aprovados os testes nativos e portáteis, 45 novos casos CIR,
oráculos de igualdade V6, 227 comparações dirigidas, 842 diferenciais
(165 CLI, 37 CIR re-assinados, 640 mutações), M4/M9 e a compatibilidade de 153 seletores anteriores (18.561 palavras/PCs e
524 rotas). Artefato lifecycleplans: 569.225 bytes.
Evidência: `bootstrap/native-identity-binding.txt`.

As três importações diretas `layout_freestanding_source`,
`layout_process_cir`, `layout_validate_tokens` permanecem.
Próximo trabalho: migrar a orquestração de digest e os efeitos de
publicação do documento/token e adaptadores de saída, sem wrappers.
Gate integral e benchmarks adiados; reprodução independente pendente.

### M10 — SHA-256, publicação e extensão de documentos (2026-12-30)

Seletores 242–244: o plano SHA-256 governa toda a inicialização, o
preenchimento das duas regiões, leitura, extensão de palavras, rodadas,
soma do estado e publicação hexadecimal. Os 100 slots de trabalho
são uma concessão fixa; o adaptador apenas liga regiões e despacha
primitivas escalares AILIG já compiladas, sem laços SHA em C. A versão
portátil mantém o SHA em C como referência independente. O plano de
publicação controla a validade dos metadados e escreve o comprimento
dos resultados, inclusive revogação. O plano de bytes controla igualdade
canônica, reconhecimento do prefixo de registro e a extensão newline/NUL
com preflight. Ponteiros e liberação física da memória ainda são
responsabilidade do adaptador. A geração das instruções é verificável,
sem novo opcode ou wrapper de serviço C.

Aprovados vetores SHA independentes, concessões e falhas de combustível,
426 casos de bytes/terminação, publicação borrowed/owned, 191 falhas
de alocação de tokens, 227 comparações dirigidas, 842 diferenciais no
artefato final (165 CLI, 37 CIR re-assinados, 640 mutações), M4/M9 e
preservação de 156 seletores anteriores (18.824 palavras/PCs, 527 rotas).
Shard lifecycleplans: 602.279 bytes.
Evidência: `bootstrap/native-sha-publication.txt`.

As três importações diretas `layout_freestanding_source`,
`layout_process_cir`, `layout_validate_tokens` permanecem. Próximo
trabalho: integrar os proprietários de metadados e as chamadas de
efeitos de análise/emissão em continuidades AILIG, até remover os
serviços C, sem substituí-los por wrappers. O perfil de memória atual
ainda não expressa diretamente a rotina SHA completa com múltiplas
concessões/bitwise; o plano limitado evita depender desse suporte.
A próxima etapa estrutural é testar/expandir as combinações de memória
necessárias (múltiplas regiões, estado de controle e operações escalares)
para implementar os efeitos de análise/emissão em AILIG propriamente
dito. Não introduzir callbacks que simplesmente executem os três serviços
C residuais. Preservar concessões, efeitos de erro e oráculos portáteis.
Gate integral, otimização de execução e reprodução independente continuam
pendentes; nenhum benchmark executado nesta fase.

### M10 — aritmética de memória e limite estrutural de ciclos (2026-12-30)

Seletores 245–250: classificação exata, tipagem, forma CIR e emissão
AMD64 para `u64.sub.wrapping`, `u64.mul.wrapping`, `u64.and`, `u64.or`
e `u64.xor` em caminhos de referências emprestadas, buffers u64 e
slices/arrays de bytes já admitidos. As operações são puras, exigem dois
operandos u64 e produzem u64; o protocolo de concessões, alinhamento,
limites, expiração e efeitos de memória não foi ampliado. A forma CIR
é a já existente para operações binárias; não há novo opcode da VM.
O backend Python e o caminho C portátil foram ampliados como referências;
o caminho nativo utiliza planos AILIG e apenas materializa instruções.
O gerador agora rejeita expressamente índices de registradores fora de
0–15. A auditoria preserva todos os 159 seletores anteriores.

Evidência: `bootstrap/native-memory-binary.txt`. O teste
`python -m tools.bootstrap.test_memory_binary READER` valida os três
perfis, CIR, assembly fonte/CIR, tipos incorretos, opcodes desconhecidos
e execução AMD64. Integrado ao gate futuro de rebuild.

**Limite estrutural confirmado:** o CIR estruturado 0.3/0.4 exige grafo
de blocos acíclico (`_validate_structured_body` e `call_graph_0_4.order`).
A análise de escopos inseguros de memória e a análise de proveniência
também dependem da ordem DAG. A fixture `borrowed_cycle.ailig` é rejeitada
pelo validador Python e pelo leitor nativo. Não relaxar essa garantia
na versão congelada. Uma extensão versionada deverá definir repetição
limitada explícita, estado inicial e de retorno, concessões/invariantes
de empréstimo entre iterações, combustível/limites e prova de equivalência
entre os validadores Python/Rust, interpretador e emissor nativo. Antes
de adotá-la, verificar caminhos de repetição pelos planos limitados já
existentes, que não exigem ciclos no grafo de um corpo de memória.
Operações com trap, shifts, chamadas/saídas de efeitos complexos e
concessões múltiplas arbitrárias permanecem fora desta extensão.

Continuam as três importações diretas `layout_freestanding_source`,
`layout_process_cir`, `layout_validate_tokens`. Não foram substituídas
por wrappers. A próxima etapa deve resolver a representação de repetição
e os efeitos complexos das continuidades de análise/emissão, sem modificar
silenciosamente o contrato congelado. Nenhum benchmark ou gate integral;
otimização de desempenho e reprodução independente continuam pendentes.

### M10 — repetição limitada e proveniência direta (2026-12-30)

A repetição necessária ao bootstrap pode executar na máquina de palavras
existente. O CIR 0.3/0.4 continua acíclico: nenhum opcode novo, alteração
normativa, callback de serviço C ou importação adicional. Seletores
251–253:

- 251 percorre todos os blocos contíguos de uma função e suas operações;
  valida a extensão, limites de blocos/operações, contagem verificada e
  callee. Contagem e emissão usam o mesmo plano, com concessão de saída
  exata. O adaptador não percorre mais os blocos/chamadas internamente.
- 252 consome diretamente descritores de arestas, tags dos destinos,
  slots e estados de empréstimo. A mesma regra de junção anterior
  verifica identidade, transferência de proprietários e máscaras de
  retorno. A projeção intermediária C de arestas foi removida.
- 253 reúne leitura de metadados das operações, resolução do resumo do
  callee, transições de empréstimo e marcação da identidade liberada
  em uma repetição com estado. As regras escalares 74/75 permanecem
  autoritativas. Não há matrizes intermediárias de metadados/free no
  caminho de produção. Os planos anteriores 73/79/118/208/209 continuam
  disponíveis para comparação e compatibilidade. Em falha, escritas
  parciais permanecem privadas à função rejeitada; não são publicadas.

As concessões são vinculadas por extensão e por ABI estático; contagem,
índices, combustível, limites e não sobreposição são verificados pela
máquina. Esse recorte comprova repetição segura no runtime experimental,
não constitui suporte geral a laços em programas AILIG. O nível externo
ainda liga concessões não contíguas e coordena validação/proveniência por
função/bloco. Próxima etapa: continuar a composição das fases em AILIG
sem simplesmente adotar callbacks para os serviços C. Uma extensão
normativa de laço só deve ser desenvolvida se a repetição limitada não
for suficiente para a migração.

Evidência: `bootstrap/native-memory-repeat.txt`. Permanecem as três
importações diretas `layout_freestanding_source`, `layout_process_cir`,
`layout_validate_tokens`. Gate integral, benchmark/otimização e
reprodução independente continuam pendentes.

### M10 — proveniência integral por função e CFG direto (2026-12-30)

Seletor 254 compõe, na geração do plano AILIG, a ordenação topológica
direta do CFG, a entrada dos empréstimos, as operações e as junções de
todos os blocos de uma função. Uma única execução da máquina de palavras
V5 recebe sete concessões; não há chamada recursiva da VM nem opcode
novo. Os subplanos são incorporados com rótulos e regiões remapeados e
seus resultados controlam a etapa seguinte. Índices de blocos, extensão
dos descritores, slots ativos, contagem total e combustível são
verificados. A ordem direta usa Kahn com raiz única entry, destino
válido e processamento de todos os vértices; ciclos e componentes
desconectados rejeitam antes da proveniência.

Removidos do caminho nativo as concessões e alocações intermediárias
de CSR do CFG, o laço C por bloco e as chamadas separadas da máquina
de palavras por entrada/operações/junção. A memória de trabalho da
função é limitada (255 blocos, até 258 slots, controle e estados);
a tabela de graus é reutilizada como marcação de visitados. O adaptador
usa áreas fixas de stack, em vez das antigas alocações temporárias
do CFG, e publica a máscara de retorno apenas após sucesso. A versão
por bloco e o modo de ordem fornecida existem para oráculos; as regras
escalares e os planos 76/251–253 permanecem compatíveis.

Aprovados 256 comparações de proveniência (92 aceitas/164 rejeitadas),
oito topologias até 255 blocos com ordem física invertida, seis
rejeições explícitas de CFG/ordem inválidos, 223 comparações CLI de
memória, 1.152 execuções AMD64 da suíte binária, oráculos nativo e
portátil, M4/M9 e os 168 seletores anteriores (20.187 palavras/PCs,
537 rotas). Artefato lifecycleplans: 858.818 bytes.
Evidência: `bootstrap/native-path-provenance.txt`.

Próximo limite estrutural: a unidade do plano agora é a função, pois
cada uma das até 64 funções mantém uma alocação independente de
blocos, enquanto a máquina admite no máximo oito concessões simultâneas.
O desenho seguinte deve substituir esses proprietários por uma arena
modular de blocos com intervalos/offsets validados, respeitando o
orçamento de 128 MiB e sem manter ponteiros pendentes através de resize.
Não produzir uma simulação de self-host via wrappers C. A divisão dos
seletores em shards deve ser revisitada antes do limite de fonte de
1 MiB. A norma CIR 0.3/0.4 continua acíclica.

Permanecem `layout_freestanding_source`, `layout_process_cir`,
`layout_validate_tokens`. Nenhum benchmark nem gate integral de
bootstrap; otimização e reprodução independente seguem pendentes.


## M10 — arena modular e CSR direto (2026-12-30)

Implementados os seletores 255–257. O bloqueio de alocações de blocos
não contíguas da etapa anterior foi resolvido: fonte e CIR usam uma
arena nativa compartilhada de até 1137 blocos (128 MiB), com offsets
validados antes de vincular ponteiros. O AILIG controla crescimento,
partição, contagem e emissão CSR do grafo de chamadas de todo o módulo.
O host C não repete mais a contagem/emissão por função. O caminho C
portável permanece como referência; o aproveitamento do espaço comum
pode admitir módulos antes rejeitados por capacidade fragmentada.

Validados: 187 comparações CLI em 41 fontes; oráculos de arena e
falhas do provedor, limite físico exato, composição de até 64 funções;
169 seletores anteriores preservados; suíte binária e oráculos JSON/CIR.
Evidência: `bootstrap/native-module-arena.txt`.

Próximo passo: o seletor 254 ainda exige grants locais com base zero
e scratch por função. Refatorar os endereços para intervalos modulares
verificados ou estabelecer vistas dinâmicas checadas, permitindo
compor o processamento em ordem de dependência sem callback C.
Dividir o shard lifecycle antes de exceder 1 MiB (agora 890357 bytes).
Continuam os três imports C: `layout_freestanding_source`,
`layout_process_cir`, `layout_validate_tokens`. Sem benchmark nem
gate integral de bootstrap; reprodução independente ainda pendente.

## M10 — proveniência modular (2026-12-30)

Os planos 258–260 em `graphplans` assumem a ordenação e a proveniência
do módulo, as assinaturas e quatro etapas de tipagem por bloco. A
composição de terminadores ainda precisa de acesso à arena de blocos.
O plano 260 já ocupa as oito regiões V5. Vincular a arena completa
sobre as operações graváveis violaria a regra de não sobreposição.
A próxima etapa é usar uma única região com offsets e limites por campo.
Permanecem os três imports C e a validação integral do bootstrap.
Ver `bootstrap/native-module-provenance.txt`.
