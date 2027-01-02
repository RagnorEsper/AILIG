# Auditoria do bootstrap em Linux x86-64

## Ciclo de recursos e ordenação após o PR #75

Base [2ab92ae](https://github.com/RagnorEsper/AILIG/commit/2ab92aeb0088c01d8b4a0017873416eb3e0f3aee). A ligação direta do objeto reconstruído a partir do M9 fixado ainda termina com código 1. A entrada Linux tem quatro referências a três símbolos externos.

| Alcance com o mesmo compilador | Base | Candidato |
| --- | ---: | ---: |
| Funções C distintas | 291 | 282 |
| Compartilhadas pelas três entradas | 134 | 120 |
| `layout_freestanding_source` | 135 | 122 |
| `layout_process_cir` | 234 | 221 |
| `layout_validate_tokens` | 290 | 280 |
| Callbacks C em `.step` | 0 | 0 |

As linhas de alcance se sobrepõem. O total inclui as funções de vínculo restantes. Ele varia conforme o compilador e as decisões de otimização. O critério final continua sendo a ligação direta e a reprodução sem C.

### Trabalho executado por AILIG

- O plano 192 deriva a próxima solicitação da regra 863. Para fonte, classifica, normaliza, indexa e restaura os delimitadores. Para CIR de memória, lê diretamente as funções, blocos, parâmetros, tipos e operações. Compara tamanho, terminador e bytes antes de permitir a emissão. Encerra também a tentativa interrompida.
- O plano 135 grava os quinze fragmentos e os cinco campos de resumo no destino pendente. Os corpos usam o intervalo da própria saída. Uma falha de crescimento preserva o descritor. O modo de descarte só libera uma região própria. O plano 243 conserva o controle de publicação.
- O plano 265 ordena e elimina duplicatas no conjunto de até dez descritores selados de memória ou registros. O 266 usa intercalação estável para chaves de tamanho variável no caminho escalar. O caminho nativo deixou de chamar comparadores C para tipos e blocos.

| Chamada do plano 192 | Regiões fixas | Regiões próprias |
| --- | --- | --- |
| Modo 5, primeira leitura de CIR de memória | 0 estado, 1 documento, 3 strings, 4 nós, 5 e 6 vazias, 7 banco de chaves | 2 área de trabalho |
| Modo 3, fonte, registro ou retomada | 0 estado, 1 documento | 2 área de trabalho, 3 texto, 4 linhas, 5 blocos, 6 bytes canônicos |
| Modo 4, encerramento após interrupção | 0 estado, 1 documento | Mesmas posições do modo 3, com o que sobreviveu à falha |

O estado contém fase, opções da chamada, extensão, quantidade de linhas, rota e tamanho da estrutura escalar. A entrada de CIR não empresta nós durante a liberação. O índice de linhas é descartado após a extração. A representação canônica é liberada antes de gerar a saída solicitada.

### Evidência local em Linux x86-64

Duas construções independentes em diretórios novos, com o mesmo conjunto de entradas M9, produziram objetos e leitores idênticos no primeiro estágio hospedado.

| Arquivo | SHA-256 |
| --- | --- |
| `bootstrap.o` | `4a0d7042c0a296b173701a09ab04bfc2f7b9c2abe6aadd9aaa2c0a43a5e109b1` |
| `reader` | `e2ecd5efaff7e3fd653d41242ac1ff702ee7bd1747f941fcb72f52a10b61d7c7` |

- Os 11 componentes foram validados. Em 46 arquivos e suas variações, 684 comparações de código de saída, saída padrão e erro coincidiram com a base. Os casos incluem CRLF, ausência de LF final, NUL e truncamento.
- Passaram os testes de memória, registros, diagnósticos, limites dos buffers, tokens, AMD64, sondagem do leitor e memória binária. A última suíte inclui 90 comparações, sete rejeições e 1.152 execuções AMD64. A auditoria de composição cobriu 25 exemplos em cinco modos e casos negativos.
- As verificações específicas incluem 320 combinações de metadados, 72 ciclos com fonte ou CIR, quatro interrupções por alocação ou combustível, 1.025 chaves, descarte repetido, destino emprestado e retomada após falha. A versão inicial da ordenação recusava bytes em V2. O teste AMD64 reproduziu o erro e passou após a troca para V3.
- O [job de grafos da base](https://github.com/RagnorEsper/AILIG/actions/runs/53261876460/job/164942551319) foi cancelado após o prazo de 15 minutos. O candidato reserva 35 minutos para essa suíte, mantendo os testes e os prazos das outras suítes.

### Barreira para a ligação direta

O controle de recursos saiu do laço de `freestanding_process`, mas o [executor](../tools/bootstrap/memory.inc) ainda resolve os efeitos tipados 1–10 e 12–15. O efeito 11 já é interno. A estrutura `borrowed_path` guarda tanto `block_start` quanto uma vista `blocks` criada por `borrowed_bind_arena`. A primeira chamada de CIR já utiliza oito regiões. O plano semântico 261 vincula sete, incluindo assinaturas, metadados, tipos e os caminhos do módulo. A composição direta das duas listas ultrapassa a ABI.

A próxima etapa deve retirar as vistas persistentes de blocos. Passar apenas índices validados entre fases e vincular as regiões necessárias a cada uma, como no modo 5. Cobrir a movimentação física da arena, o encerramento antecipado e o caminho que entra por CIR. O hospedeiro também mantém a conversão de argumentos dos modelos de emissão, a validação de tokens e o executor externo de CIR. As reconstruções completas em duas cadeias e a reprodução por terceiros continuam como critérios de aceite.

## Registro anterior após o PR #74

O novo candidato elimina os 20 callbacks de regra escritos em C e a função `sha_no_resize`. Os três símbolos de entrada continuam necessários. A prova direta em Linux x86-64 terminou com código 1 e quatro referências indefinidas. A chamada de CIR aparece duas vezes.

| Medida com GCC 14.2 e GNU ld 2.44 | Base c623b11 | Candidato |
| --- | ---: | ---: |
| Funções C distintas alcançáveis | 313 | 291 |
| Compartilhadas pelas três entradas | 150 | 134 |
| `layout_freestanding_source` | 151 | 135 |
| `layout_process_cir` | 256 | 234 |
| `layout_validate_tokens` | 312 | 290 |
| Callbacks C em `.step` | 20 | 0 |

A redução de 22 funções inclui os 20 seletores, `body_reference` e `sha_no_resize`. O compilador pode mudar a contagem. Os 123 inicializadores ativos de `.step` referenciam `ailig_graph_main`. A entrada estática em assembly seleciona o símbolo. As decisões, a validação dos campos, o tratamento de referência ausente e a ordem dos argumentos ficam em AILIG.

### Regras e regiões

O montador resolve `RULE` e os 16 bits inferiores de `PAIR_PREFIX` por plano. As regiões nos bits superiores ficam intactas. Os identificadores locais 38, 45, 48, 111 e 900 têm usos distintos. Os planos gerados usam [selector_registry.py](../tools/bootstrap/selector_registry.py). O plano 23 fica em [graph.ailig](../bootstrap/graph.ailig) e usa 1623 e 1631 para as ações 599 e 607. A comparação local entre o objeto anterior e o novo percorreu 25.382 palavras de 179 seletores gerados e cinco planos manuais. Mudaram 375 operandos de regra. Foram exercitados os 85 destinos, incluindo os que compartilham código. As 161 combinações distintas dos 20 callbacks antigos coincidiram em 35.098 comparações com valores extremos e amostras determinísticas. O repositório mantém testes de fronteira sem reintroduzir os seletores antigos.

A máquina aceita uma execução com regiões fixas, sem máscara de propriedade, provedor de memória ou descritor de publicação. Os contratos V1 a V6 permanecem. Há 98 pontos de chamada no código, dos quais 87 estão ativos no leitor standalone após o pré-processamento. A saída emprestada usa regiões fixas nos planos 135 e 154. O texto de JSON no plano 136 usa V5 apenas quando precisa de alocação própria. Os planos com donos reais continuam recebendo a capacidade de redimensionar. A comparação de bytes do plano 244 usa duas regiões fixas. A normalização do mesmo plano mantém V5.

### Evidência do candidato

O pacote M9 Linux do [run 50195304738](https://github.com/RagnorEsper/AILIG/actions/runs/50195304738), artefato 17181427249, passou na verificação do SHA-256 fixado. O manifesto foi gerado com esse ZIP. Duas reconstruções do primeiro estágio hospedado coincidiram. O objeto ficou em `7631bce68399762bdf417552b4fd009222f4e15c327c6bb0490f5767e6389c9e` e o leitor em `f0e9dbfdddf2ea4a99fa91ce04526cea37d8cf36665e06c441b3407b0fdea8dc`.

Os 11 componentes passaram em validação nativa. Antes da última restrição dos dois caminhos de saída emprestada, o leitor reproduziu o CIR e o assembly de declaration, flow, value, graph e module, com igualdade byte a byte ao M9. A versão final passou nos testes da máquina, JSON portátil e nativo, formato, reuso de projeções, tokens, diagnósticos, memória, registros, buffers e AMD64. As comparações binárias cobriram 90 casos de CLI, sete rejeições e 1.152 execuções. A prova dos estágios 2 e 3 do candidato completo continua pendente.

Para reproduzir o primeiro estágio e localizar os símbolos pendentes, use o ZIP interno do artefato e diretórios novos.

```sh
python -I -S tools/bootstrap/prepare_m9.py "$M9_ZIP" ./inputs
cmp bootstrap/m9-inputs.sha256 ./inputs/SHA256SUMS
sh tools/bootstrap/from_m9.sh ./inputs ./m10 --stage1-only
sh tools/bootstrap/audit_host_closure.sh --detail
python -m unittest tools.bootstrap.test_native.NativeTests
sh tools/bootstrap/audit_host.sh ./m10/stage1/bootstrap.o ./proof
```

Sem a opção `--stage1-only`, o script de M9 mantém a reprodução completa. A opção curta serve para diagnóstico. A auditoria de ligação exige sucesso independente para fechar M10-E.

### Limite estrutural observado no PR #75

O plano 192 agenda o trabalho, mas o laço de `freestanding_process` em [memory.inc](../tools/bootstrap/memory.inc) ainda executa os efeitos 1 a 15. Os efeitos 2 e 4 normalizam e indexam a fonte e materializam descritores. Os efeitos 7 a 10 constroem a representação canônica. O efeito 11 compara os bytes. Os efeitos 12 a 15 emitem CIR ou assembly. A execução precisa do documento, das regiões temporárias e dos buffers de saída. Uma regra pura recebe apenas três palavras além do identificador. Não pode adotar os ponteiros mantidos em `json_buf` e `borrowed_module`. Os planos 134 e 219 ainda gerenciam a arena e a liberação parcial por chamadas separadas.

Naquele ponto, o corte proposto era representar a montagem de um corpo com offsets e comprimentos, conservar o dono entre as etapas de 263 e 243 e testar falha parcial, reentrada e liberação única. Só retirar a entrada de fonte depois que o mesmo ciclo funcionar para documentos recebidos por CIR. `cir_effect_step` continua sendo uma chamada C direta. Ela não é um callback de `.step`. A prioridade é migrar os efeitos pendentes e a propriedade das regiões, sem criar outra família de callbacks.

## Registro histórico anterior à migração

Revisão de referência [f6776d7](https://github.com/RagnorEsper/AILIG/commit/f6776d7917c14e7a6de2963136a7fc3dd0f178c6), PR #73. As [25 verificações de bootstrap](https://github.com/RagnorEsper/AILIG/actions/runs/53232069297) passaram com host C. As mudanças de auditoria têm sua própria revisão. M10-E continua aberto.

### Alcance original

O leitor completo é estático. Ele não tem seção dinâmica ou símbolos indefinidos. Mesmo assim, a ligação incorporou código de `scopes.c` e dos arquivos que ele inclui. A entrada Linux faz quatro chamadas para três funções distintas. O processamento de CIR atende tanto entrada direta quanto a saída intermediária de uma compilação.

| Entrada | Funções C alcançáveis | Callbacks C de passo | Responsabilidade |
| --- | ---: | ---: | --- |
| layout_freestanding_source | 151 | 14 | Roteamento, execução de efeitos 192 e ciclo de vida das regiões |
| layout_process_cir | 256 | 20 | Parser, verificação, escolha de perfil, emissão AMD64 e limpeza em torno de 237 |
| layout_validate_tokens | 312 | 20 | Decodificação, escopos, emissão escalar e revalidação do CIR em torno de 190 |

O levantamento com GCC 14.2, GNU ld 2.44 e inlining desativado encontrou 313 funções distintas. Dessas, 150 aparecem nas três entradas, 106 em duas e 57 em uma. São referências alcançáveis no objeto, inclusive por ponteiro. A execução de um caso individual pode percorrer um subconjunto. Os números dependem do compilador.

**A revalidação liga as entradas entre si.** Os 256 nomes de CIR estão entre os 312 alcançáveis por tokens. A fonte compartilha 150 dos seus 151 nomes com CIR. Trocar apenas a função pública da fonte deixaria quase todo o mesmo código alcançável. O caminho de tokens chama `layout_check_cir`, que volta a `layout_process_cir`. O último também usa `freestanding_process`.

A contagem de callbacks considera os inicializadores nomeados de `.step` da compilação nativa, cruzados com os símbolos C realmente retidos. Não inclui provedores de memória, como `sha_no_resize`. O número de ação sozinho não identifica a regra. Por exemplo, 900 seleciona funções distintas em `sha_plan_step` e `cir_name_step`. Uma migração deve preservar a família, a ordem dos argumentos, o resultado e os erros. Os 20 callbacks não são 20 novas importações.

### Ferramentas, processos e limites da base

| Origem | Observação e consequência |
| --- | --- |
| M9 fixado e prepare_m9.py | Python prepara 11 componentes escalares. Para os 17 auxiliares de armazenamento, o pacote original produziu CIR idêntico, mas o emissor recusou as 17 assinaturas. A emissão nativa de Flow também falhou nos dois exemplos da auditoria. |
| from_m9.sh e storage_abi.h | O leitor temporário usa AILIG_SEED_STORAGE com acessos em C. O primeiro estágio normal já liga os 17 auxiliares gerados. O script agora exige o manifesto versionado antes de conferir cada arquivo. |
| rebuild.sh, storage.py e native.py | O caminho hospedado volta a compilar scopes.c. A reprodução em Python também cria scopes.so e usa bibliotecas carregadas no processo de testes. O modo explícito --no-c da reconstrução exclui os fontes C e Python após a semente e não admite retorno automático ao host. |
| generate_index_plans.py e generate_json_plan.py | Geram cinco partições de planos e a seleção de rotas. Alterações manuais nos arquivos gerados podem desaparecer. Verificar com --check. O comparador agora inclui os 11 componentes em lugar de seis. |
| Assembly e ferramentas GNU | O runtime, a entrada, os serviços Linux e o despacho continuam em assembly. O caminho direto usa as e ld. O script também usa shell e utilitários externos. Uma ligação sem C não demonstraria que todo o bootstrap está escrito em AILIG. |
| Rust, Python e C de teste | O CI prepara Rust, valida referências e executa testes escritos em outras linguagens. As dependências dessas suítes devem ser registradas separadamente. O teste de runtime agora importa as suítes de reconhecimento somente nos casos que as utilizam. |
| CI e subprocessos | Houve execuções simultâneas de revisões diferentes do PR #73. A proposta limita a concorrência por PR. Em reprodução controlada, o prazo aplicado só ao shell deixou um filho escrever depois do prazo. GNU timeout aplicado ao grupo impediu a escrita. O teste das duas cadeias conserva as quatro horas e usa esse mecanismo. Não foi demonstrado que um processo preso causasse as três referências do ligador. |

O ambiente não permitiu rastreamento por ptrace. Fontes, objetos e chamadas de sistema foram inspecionados estaticamente. Com diretório vazio, entrada padrão e PATH sem ferramentas, os cinco modos funcionaram sobre exemplos escalar, memória e registro. Não apareceu necessidade de abrir Python ou Rust nesses caminhos. Esse teste não substitui isolamento integral ou rastreamento de todas as execuções.

### Evidências e limites dos testes da base

- O manifesto preparado de novo com o pacote M9 coincidiu com o versionado. O estágio 1 hospedado foi reproduzido. O objeto e o leitor permaneceram idênticos após separar a montagem direta do invólucro do pré-processador.
- SHA-256 de bootstrap.o igual a `1c057eb094e2b821c9b95193cb3e2b1bcc43bba2a42f068c1b66990b6f62de5a`.
- SHA-256 de reader igual a `7d36705112f75e21dbe6429c22f06402dc443b0425512c92a0530db4b34a8622`.
- A auditoria antiga aceitou um objeto com o host C pré-ligado. O novo teste exige o bootstrap.s vizinho, remonta e compara o objeto, liga a cópia independente e verifica os símbolos. A origem do assembly ainda exige uma cadeia confiável. Alterar assembly e objeto juntos ultrapassa a garantia dessa comparação.
- Com o objeto correto a ligação direta falhou nas três importações. Em um ensaio de orquestração com saídas anteriores conferidas, as duas séries do modo estrito pararam no estágio 2 sem produzir leitor. Essa repetição usou artefatos gravados e não certifica duas recompilações autônomas.
- O leitor de tokens montado sem cc preservou os 15 resultados e o binário. Ele não valida módulos. A suíte de memória passou em 90 comparações de CLI, sete rejeições e 1.152 execuções AMD64. A auditoria de composição completou 25 casos positivos em cinco modos. Agora exige que a referência e o nativo rejeitem o ciclo intencional. Também passaram os limites de 255 blocos e 64 funções, o caso de junção com 74 blocos, as provas de memória, os diagnósticos e os testes de runtime.
- O comparador ampliado descobre os 11 componentes. A comparação integral de todos eles em dois leitores novos continua a ser executada na qualificação, separada dos ensaios acima.

### Rota original para remover o host

1. Migrar primeiro as rotinas compartilhadas de saída e a propriedade de regiões. Compor a montagem de corpos do plano 263 com o fechamento 243. Usar V6 quando houver vários donos, com deslocamentos verificados, limpeza em falha e nova tentativa. V6 conserva o teto de oito regiões. Doze inicializadores nativos já pedem oito. Agrupar dados por arena antes de propor alteração de ABI.
2. **Concluído no candidato atual.** Substituir as famílias de callbacks puros por regras AILIG com contratos explícitos. Começar pelos 14 compartilhados. Medir a remoção por referências retidas. Preservar o limite de combustível e o grafo acíclico das versões 0.3 e 0.4. Usar os planos de repetição limitada já existentes e só propor mudança de linguagem se faltar uma operação comprovadamente indispensável.
3. Transferir os efeitos e o estado de `freestanding_process` ao plano 192. O plano 264 já percorre as linhas. Cobrir fonte e entrada de CIR que compartilham o executor. Eliminar a primeira chamada externa quando o caminho completo passar sem o host.
4. Migrar o parser, a propriedade do documento, a validação e a emissão de CIR que restarem sob 237. Em seguida, encerrar a cadeia de tokens sob 190, inclusive a revalidação privada. Conferir as duas chamadas de CIR em assembly e as referências internas de tokens.
5. A cada retirada, reduzir a lista permitida na CI e verificar ambos os perfis de saída e as rejeições. Manter a referência portátil fora da ligação candidata. Descartar qualquer solução que simplesmente mova o executor para uma biblioteca, outro processo ou um trecho de assembly.
6. Passar a auditoria direta, reconstruir duas vezes sem C após a semente, comparar estágios 2 e 3 e exigir reprodução externa. Para dispensar C também na origem, substituir o leitor temporário M9 por uma semente verificada que emita os 17 auxiliares e documentar sua origem. Rastrear separadamente os scripts, o montador, o ligador e a entrada Linux remanescentes.

## Reprodução local

Executar na raiz em Linux x86-64. Usar diretórios novos e uma semente confiável. O modo de diagnóstico depende de GCC. A ligação direta usa binutils.

```sh
sh tools/bootstrap/audit_host_closure.sh --detail
python tools/bootstrap/generate_index_plans.py --check
python -m tools.bootstrap.audit_composition ./build-m10/stage1/reader
python -I -S tools/bootstrap/audit_buffers.py PACKAGE.zip ./build-m10 --stage1-only
sh tools/bootstrap/audit_host.sh ./build-m10/stage1/bootstrap.o ./audit-direct
```

A auditoria de buffers retorna 1 para a limitação do M9 mesmo se o leitor passar. A opção --readers-only isola o veredito dos leitores. A auditoria de ligação retorna 1 enquanto houver importações, 2 para evidência inconsistente ou erro de ferramenta e 0 somente com ligação e verificações funcionais aprovadas. Depois do retorno 0, executar a prova completa sem o host.

```sh
sh tools/bootstrap/rebuild.sh ./build-m10/stage1/reader ./build-direct --no-c
```
