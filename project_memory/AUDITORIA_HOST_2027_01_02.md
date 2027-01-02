# Auditoria do bootstrap em Linux x86-64

Revisão de referência [f6776d7](https://github.com/RagnorEsper/AILIG/commit/f6776d7917c14e7a6de2963136a7fc3dd0f178c6), PR #73. As [25 verificações de bootstrap](https://github.com/RagnorEsper/AILIG/actions/runs/53232069297) passaram com host C. As mudanças de auditoria têm sua própria revisão. M10-E continua aberto.

## O que ainda puxa C

O leitor completo é estático. Ele não tem seção dinâmica ou símbolos indefinidos. Mesmo assim, a ligação incorporou código de `scopes.c` e dos arquivos que ele inclui. A entrada Linux faz quatro chamadas para três funções distintas. O processamento de CIR atende tanto entrada direta quanto a saída intermediária de uma compilação.

| Entrada | Funções C alcançáveis | Callbacks C de passo | Responsabilidade |
| --- | ---: | ---: | --- |
| layout_freestanding_source | 151 | 14 | Roteamento, execução de efeitos 192 e ciclo de vida das regiões |
| layout_process_cir | 256 | 20 | Parser, verificação, escolha de perfil, emissão AMD64 e limpeza em torno de 237 |
| layout_validate_tokens | 312 | 20 | Decodificação, escopos, emissão escalar e revalidação do CIR em torno de 190 |

O levantamento com GCC 14.2, GNU ld 2.44 e inlining desativado encontrou 313 funções distintas. Dessas, 150 aparecem nas três entradas, 106 em duas e 57 em uma. São referências alcançáveis no objeto, inclusive por ponteiro. A execução de um caso individual pode percorrer um subconjunto. Os números dependem do compilador.

**A revalidação liga as entradas entre si.** Os 256 nomes de CIR estão entre os 312 alcançáveis por tokens. A fonte compartilha 150 dos seus 151 nomes com CIR. Trocar apenas a função pública da fonte deixaria quase todo o mesmo código alcançável. O caminho de tokens chama `layout_check_cir`, que volta a `layout_process_cir`. O último também usa `freestanding_process`.

A contagem de callbacks considera os inicializadores nomeados de `.step` da compilação nativa, cruzados com os símbolos C realmente retidos. Não inclui provedores de memória, como `sha_no_resize`. O número de ação sozinho não identifica a regra. Por exemplo, 900 seleciona funções distintas em `sha_plan_step` e `cir_name_step`. Uma migração deve preservar a família, a ordem dos argumentos, o resultado e os erros. Os 20 callbacks não são 20 novas importações.

## Ferramentas, processos e limites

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

## Evidências e limites dos testes

- O manifesto preparado de novo com o pacote M9 coincidiu com o versionado. O estágio 1 hospedado foi reproduzido. O objeto e o leitor permaneceram idênticos após separar a montagem direta do invólucro do pré-processador.
- SHA-256 de bootstrap.o igual a `1c057eb094e2b821c9b95193cb3e2b1bcc43bba2a42f068c1b66990b6f62de5a`.
- SHA-256 de reader igual a `7d36705112f75e21dbe6429c22f06402dc443b0425512c92a0530db4b34a8622`.
- A auditoria antiga aceitou um objeto com o host C pré-ligado. O novo teste exige o bootstrap.s vizinho, remonta e compara o objeto, liga a cópia independente e verifica os símbolos. A origem do assembly ainda exige uma cadeia confiável. Alterar assembly e objeto juntos ultrapassa a garantia dessa comparação.
- Com o objeto correto a ligação direta falhou nas três importações. Em um ensaio de orquestração com saídas anteriores conferidas, as duas séries do modo estrito pararam no estágio 2 sem produzir leitor. Essa repetição usou artefatos gravados e não certifica duas recompilações autônomas.
- O leitor de tokens montado sem cc preservou os 15 resultados e o binário. Ele não valida módulos. A suíte de memória passou em 90 comparações de CLI, sete rejeições e 1.152 execuções AMD64. A auditoria de composição completou 25 casos positivos em cinco modos. Agora exige que a referência e o nativo rejeitem o ciclo intencional. Também passaram os limites de 255 blocos e 64 funções, o caso de junção com 74 blocos, as provas de memória, os diagnósticos e os testes de runtime.
- O comparador ampliado descobre os 11 componentes. A comparação integral de todos eles em dois leitores novos continua a ser executada na qualificação, separada dos ensaios acima.

## Rota para remover o host

1. Migrar primeiro as rotinas compartilhadas de saída e a propriedade de regiões. Compor a montagem de corpos do plano 263 com o fechamento 243. Usar V6 quando houver vários donos, com deslocamentos verificados, limpeza em falha e nova tentativa. V6 conserva o teto de oito regiões. Doze inicializadores nativos já pedem oito. Agrupar dados por arena antes de propor alteração de ABI.
2. Substituir as famílias de callbacks puros por regras AILIG com contratos explícitos. Começar pelos 14 compartilhados. Medir a remoção por referências retidas. Preservar o limite de combustível e o grafo acíclico das versões 0.3 e 0.4. Usar os planos de repetição limitada já existentes e só propor mudança de linguagem se faltar uma operação comprovadamente indispensável.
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
