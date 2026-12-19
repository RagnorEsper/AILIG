# M8 · Transações de terminadores 0.5

O módulo Python [graph_transaction_0_5](../ailig/graph_transaction_0_5.py)
recebe de um a 16 snapshots AILIG-G 0.3 puros com nomes de módulo distintos.
A função `propose(snapshots, replacements)` associa de uma a 64 chaves
`(módulo, função, bloco)` a linhas completas de branch, jump ou return.
O identificador do terminador é o local no bloco, mesmo se o tipo de desvio mudar.
Cada linha tem até 8192 bytes. O hash da base inclui todos os snapshots,
independentemente da ordem de entrada.

O chamador fornece um conjunto de locais autorizados a
`apply(snapshots, patch, allowed)`. A API confere o hash, a base e a ordem
canônica das edições. Recompila as fontes modificadas e mantém as operações.
Cada módulo editado deve mudar sua representação compilada. A função devolve
todos os snapshots em ordem de módulo e um recibo ligado às duas revisões.
Uma falha invalida a transação inteira. O chamador deve conservar as entradas
imutáveis durante a chamada.

Os [testes](../ailig/tests/test_graph_transaction_0_5.py) comparam a saída
com o compilador Rust. Os módulos são independentes. A coordenação em memória
não grava arquivos, não executa o programa e não concede permissão de implantação.
Persistência concorrente, dependências entre módulos e avaliação com modelos
permanecem separadas.

## Reparo por exemplos

A API Python `repair(snapshots, candidates, allowed, cases)` avalia até oito
propostas na ordem recebida. O chamador fornece de 1 a 32 casos em até 64 KiB
canônicos. Cada caso identifica module, entrypoint, arguments e expected.
O resultado esperado contém type_sha256 e value. Todos os módulos devem ter
cobertura, inclusive os preservados. A execução é pura e limitada por caso.

A primeira proposta que satisfaz todos os exemplos retorna examples-passed.
Se nenhuma passar, abstained omite o resultado. O relatório registra os hashes
do escopo, dos exemplos, das propostas tentadas e das execuções. A função
`verify_repair(report, snapshots, candidates, allowed, cases)` recalcula o
relatório inteiro. Os exemplos não demonstram correção para entradas arbitrárias.
No binário Rust `ailig-graph`, `repair_cfg` recebe `snapshots`, `candidates`,
`allowed` (lista de trios) e `cases`. O comando `verify_cfg_repair` recebe
também `report` e repete a seleção a partir dos dados originais.


## Consumidor e dependências diretas e transitivas

O comando Rust `ailig-graph` com `command="link_workspace"` recebe `root`,
`snapshots`, `packages` e opcionalmente `intermediates`. Devolve o mesmo lock,
módulo ligado e hashes de camadas da API Python. O comando `apply_linked`
recebe também `expected_link`, `patch` e `allowed` (lista de trios módulo,
função e bloco). Ele verifica a ligação inicial, aplica o lote e refaz a
ligação antes de emitir a transação, o workspace e o recibo. Para módulos
independentes, `apply_cfg` recebe apenas `snapshots`, `patch` e `allowed`.

Em Python, `link_workspace(root, snapshots, packages)` recebe a fonte do
consumidor e um mapa de módulo para nome de pacote. Recompila cada provedor
com uma ou mais exportações e verifica os imports tipados pelo linker 0.3. O lock
em memória vincula a fonte, o mapa e a revisão dos provedores.

`apply_linked(root, snapshots, packages, expected_link, patch, allowed)`
exige o link_sha256 anterior, aplica a transação e refaz a ligação antes
de devolver o novo conjunto. O recibo liga ambos os hashes à transação.
O consumidor e os intermediários ficam fixos. Tabelas indiretas nos provedores
e publicação persistente permanecem fora do escopo. A operação
não executa automaticamente os testes comportamentais do consumidor.
Ambas as funções aceitam `intermediates`, um mapa opcional de pacote para fonte.
A ligação percorre os imports com até 16 pacotes e 64 corpos importados por camada.
Cada intermediário tem pelo menos uma exportação e seu hash de ligação identifica a dependência
no lock em memória do consumidor imediato. O campo `layers` registra esses hashes.
Ciclos, pacotes inalcançáveis e acessos a símbolos internos são rejeitados.


## Renomeação simultânea no módulo (Python e Rust)

`rename_private` exige a revisão do snapshot e um conjunto de funções autorizadas.
Aceita de 1 a 64 renomeações privadas, inclusive permutas sem colisão.
Atualiza chamadas diretas e tabelas fechadas sem reordenar seus índices.
O compilador rejeita tabelas que perdem a ordem canônica. A comparação do
grafo tipado exige os mesmos blocos, operandos e destinos após a substituição.
As exportações permanecem intactas.

O campo `nodes` do recibo `ailig.rename/0.5` relaciona cada ID anterior ao ID
resultante nessa revisão. A correspondência pressupõe posições preservadas
e não garante identidade após mover operações.

### Histórico e reversão em memória

`replay_renames(original, current, receipts, plan)` recompila de 1 a 16 etapas.
O chamador fornece um plano independente com `names` e `allowed` por etapa.
Cada recibo deve coincidir integralmente com o resultado reconstruído.
A função confere o snapshot final e devolve o mapa de IDs do início ao fim.
`rollback_renames` faz as mesmas verificações e devolve uma cópia do original.
O chamador deve guardar o original confiável e conferir a revisão antes de
persistir qualquer mudança concorrente. Os hashes não autenticam o autor.

No binário Rust `ailig-graph`, o comando JSON `rename` recebe `snapshot`,
`expected_revision`, `names` e `allowed` (lista de nomes autorizados).
Os comandos Rust `replay_renames` e `rollback_renames` recebem `original`,
`current`, `receipts` e `plan`. Cada etapa usa uma lista JSON em `allowed`.
O primeiro devolve o mapa de IDs e o segundo devolve o snapshot original.
Ambos rejeitam divergências sem emitir resultado parcial.

## Reparo com consumidor vinculado

Em Python, `repair_linked(root, snapshots, packages, expected_link, candidates,
allowed, cases, *, intermediates=None)` verifica a revisão antes da seleção.
Cada proposta válida é religada e testada contra exemplos do consumidor e
de cada módulo folha. Os nomes do consumidor e das folhas devem ser distintos.
Os intermediários fixos são exercitados pelas chamadas do consumidor.
A primeira falha interrompe a avaliação da proposta. Se nenhuma for aceita,
o relatório omite o resultado. O sucesso vale apenas para os exemplos fornecidos.

`verify_linked_repair` recebe o relatório antes dos mesmos argumentos e repete
a seleção. No ailig-graph, os comandos homônimos recebem os campos por nome,
com `allowed` em lista de trios e `report` para verificação.

## Transferência entre módulos em Python e Rust

`workspace_revision(snapshots)` calcula a revisão validada da coleção.
`move_private(snapshots, expected_revision, source, destination, names, allowed)`
move um conjunto de 1 a 64 funções privadas entre módulos puros. O chamador
fornece os nomes em conjunto e autoriza trios de origem, destino e função.
As funções movidas podem chamar umas às outras. Nenhuma chamada direta ou
por tabela pode cruzar o limite do conjunto, mesmo quando existe um símbolo
homônimo no destino. Exportações e assinaturas permanecem intactas.

O recibo associa os IDs das operações antes e depois da transferência.
`verify_move` recebe o relatório e os mesmos argumentos e refaz a operação.
Os comentários internos acompanham a função. Comentários externos permanecem
na origem. A operação inversa pode mudar espaços e linhas em branco.
O binário Rust ailig-graph oferece os comandos `move_private` e `verify_move`.
Ambos recebem `snapshots`, `expected_revision`, `source`, `destination`, uma lista
`names` sem duplicatas e `allowed` como lista de trios. A verificação também
recebe `report` e recalcula o resultado completo em memória.

## Visibilidade da interface em Python e Rust

`edit_exports(snapshot, expected_revision, changes, allowed)` altera de 1 a 64
declarações em um módulo puro independente. Os mapas associam nomes a booleanos.
O chamador fornece separadamente a autorização para exportar (true) ou tornar
privada (false) cada função. A revisão precisa coincidir e pelo menos uma
exportação deve permanecer. Uma mudança recusada invalida o lote inteiro.

O resultado contém o snapshot e um recibo com as revisões e listas de
exportações anterior e atual. `verify_exports` recebe também o relatório
como primeiro argumento e refaz a edição. Os comandos homônimos de ailig-graph
usam os mesmos campos JSON e `report` para a verificação. A validação preserva
assinaturas, corpos e operações. Remover exportações pode quebrar consumidores
externos, que precisam ser religados antes de qualquer publicação.

## Exportações de provedores vinculados

`edit_linked_exports(root, snapshots, packages, expected_link, changes, allowed,
*, intermediates=None)` aplica alterações em lote aos módulos folha.
Os mapas de alterações e autorizações são indexados por módulo e depois por
função. A primeira exportação na ordem canônica identifica a entrada do
manifesto em memória. Todas as exportações ficam disponíveis para importação
explícita. O consumidor e os intermediários permanecem fixos.

A operação verifica a revisão inicial, refaz a ligação e exige igualdade
integral do consumidor compilado. Uma importação quebrada invalida o lote.
O recibo registra os hashes das duas ligações e os recibos individuais.
`verify_linked_exports` recebe também o relatório como primeiro argumento.
Os comandos homônimos em Rust usam os campos por nome e `report` para
verificação. A garantia cobre o grafo fornecido pelo chamador.

## Avaliação reproduzível de seleção

Na raiz do repositório ou do pacote Linux x86-64 instalado, execute
`python -m ailig.cfg_benchmark_0_5 --check --measure`. A opção `--check`
recalcula e compara a [evidência](../ailig/evidence/cfg_benchmark_0_5.json).
A opção `--measure` mede o tempo da avaliação com instrumentação e o pico
de alocações rastreadas pelo tracemalloc. Essas medidas locais ficam fora
do hash reproduzível. Sem opções, o comando imprime a evidência completa.

Cinco tarefas sintéticas usam candidatos fixos para escolher o segundo de
três argumentos. Cada tarefa separa o exemplo de seleção de três casos de
controle. Uma regressão ocorre quando um caso antes correto passa a falhar.
Em sete tentativas, duas tarefas passaram nos controles, duas resultaram em
abstenção e uma falhou nos controles. Nesta última, o exemplo não distingue
o segundo do terceiro argumento e o primeiro candidato aceito causa uma
regressão. O teste adicional confirma que um exemplo discriminante muda a
seleção em Python e Rust. Os dados medem o seletor neste conjunto pequeno.
A avaliação com um classificador local está descrita abaixo.

## Avaliação com modelo local

Execute `python -m ailig.cfg_model_eval_0_5 --check --measure` no repositório
ou na raiz do pacote Linux x86-64. O [programa](../ailig/cfg_model_eval_0_5.py)
treina um classificador Naive Bayes multinomial e um tokenizador BPE de bytes
UTF-8 com 64 fusões sobre 18 instruções em português. A [evidência](../ailig/evidence/cfg_model_eval_0_5.json)
fixa os hashes do modelo, tokenizador, conjuntos, snapshot e resultados.

O classificador recebe apenas o texto. Para a mesma função pick, escolhe
retornar y, retornar z ou manter x. A avaliação usa outras 18 frases manuais
com seis casos por classe. O validador recebe um exemplo que distingue x das
demais alternativas. Três controles separados distinguem as três respostas.

- Modelo com 13 acertos em 18 (72,2%). Houve quatro abstenções indevidas e
  uma edição indevida, bloqueada pelo validador.
- Resultado final correto em 14 de 18 (77,8%). Das 12 mudanças necessárias,
  oito foram realizadas. As seis tarefas de preservação mantiveram o original.
- Nove tentativas, oito aceitas e nenhuma regressão observada nos controles.
- 172 tokens de entrada das instruções e 63 tokens das linhas propostas,
  retokenizadas com o mesmo BPE. Uma abstenção não emite linha.
- Em uma execução instalada, 2,031 s e 158868 bytes de pico rastreado pelo
  tracemalloc na avaliação, excluindo treino e leitura da evidência. O tempo
  inclui a instrumentação. O pico não representa a memória total do processo.

O corpus é pequeno e sintético, com uma única função e três ações fechadas.
Os números não estimam desempenho de LLM, custo de API ou economia de tokens.

## Projeção auditável

Na raiz do repositório, `python -m tools.m8.projection` lê uma solicitação JSON
de até 4 MiB da entrada padrão. Use `command` igual a `project`, o `snapshot`
de um módulo puro e uma lista `node_ids` com 1 a 64 IDs distintos.
O relatório inclui o caminho lógico e o hash da fonte, as posições com
linha e coluna iniciadas em 1 e fim exclusivo, entradas, saídas, efeitos
diretos e destinos de chamadas. Os efeitos não incluem uma análise
transitiva dos corpos chamados. O caminho não é aberto pela ferramenta.

Para conferir o relatório, envie `command` igual a `verify` com o mesmo
snapshot, a seleção original e o campo `report`. O verificador reconstrói
os dados do compilador. Uma divergência retorna código 1 e um diagnóstico
JSON em stderr. O relatório não autoriza edições ou implantação.

Execute `python -m unittest tools.m8.test_projection` após compilar o
ailig-graph. O hash do contexto selecionado é comparado com o binário Rust.

### Distribuição e verificação nativa

O binário instalado `bin/ailig-graph` recebe os mesmos campos no stdin.
Use `command` igual a `audit_projection` para criar o relatório ou
`verify_projection` para reconstruí-lo e compará-lo com `report`.
O comando anterior `project` continua retornando o texto da fonte.
O verificador nativo retorna código 1 sem resultado parcial em caso de falha.

No pacote Linux x86-64, execute `python -m ailig.audit_projection` na raiz
instalada para usar a referência Python com os comandos `project` e `verify`.
O teste `python PREFIX/bundle.py smoke PREFIX` audita um exemplo com chamada
direta, confere o hash da seleção e reproduz o relatório nativo. No Linux
x86-64, também exige a mesma projeção na implementação Python instalada.
O campo `projection_sha256` identifica o relatório verificado.

## Diagnósticos estruturados

O binário `ailig-graph`, a referência `python -m tools.m8.projection` e a
versão Linux instalada `python -m ailig.audit_projection` aceitam o comando
JSON `diagnose` com `source` e `source_name`. O nome identifica a origem
lógica. Nenhum desses comandos abre o arquivo informado ou executa o programa.

O relatório `ailig.graph-diagnostics/0.5` associa a fonte e o nome ao resultado.
Em caso de sucesso, `status` vale `accepted` e `snapshot_sha256` identifica o
snapshot recompilado. Em caso de rejeição, `status` vale `rejected` e o hash
do snapshot é nulo. O primeiro diagnóstico traz fase, gravidade, código,
linha e coluna. As posições começam em 1. Zero indica ausência de posição
para limites de entrada ou falha na construção do snapshot.

O comando `verify_diagnostics` exige ainda `report` e recompila a entrada.
Um relatório válido de rejeição retorna código 0. A automação deve verificar
`status` antes de continuar. Falhas de protocolo ou divergência de relatório
retornam código 1 sem resultado em stdout. A reprodução confirma o conteúdo
do relatório, sem autenticar seu autor.

## Conformidade de reparos no pacote

O comando `python PREFIX/bundle.py smoke PREFIX` usa os sete vetores
instalados em `conformance/graph_repairs_0_5.json`. Cada vetor inclui os
dados de entrada e o hash esperado do relatório produzido pela referência
Python. A execução usa o binário Rust do pacote, sem importar o repositório.

Quatro tarefas exigem edição aceita e três exigem abstenção. O teste confere
o conjunto de tarefas, o hash e o estado, reproduz todos os relatórios e
reaplica cada edição aceita de forma independente. Inclui uma ligação
transitiva e a recusa de uma mudança incompatível com o consumidor.
O campo `repair_reports` do resultado associa cada tarefa ao hash validado.

Para conferir a origem dos vetores, execute `python -m unittest tools.m8.test_repairs`
na raiz do repositório após compilar o ailig-graph. O gerador
`python -m tools.m8.repair_vectors` escreve os vetores na saída padrão.
Todos os exemplos são visíveis ao seletor nesta verificação de conformidade.
A avaliação comparativa continua reservada para depois da revisão geral.

## Aceite experimental

O [registro de aceite](AILIG_M8_ACCEPTANCE.json) identifica a implementação
e as nove execuções de CI. O alvo local é Linux x86-64 com os binários de
depuração compilados com Cargo e dependências travadas a partir da árvore
Git indicada. O pacote experimental foi criado com `create_bundle` e
instalado com `install` em diretório temporário. O verificador externo usa
apenas a biblioteca padrão do Python e os arquivos instalados.

Para reproduzir a verificação, use o pacote da revisão indicada e execute
`python -I tools/m8/acceptance.py PREFIX --check docs/AILIG_M8_ACCEPTANCE.json`
na raiz do repositório. O comando muda para um diretório vazio, executa
o smoke e verifica edição, escopo, revisão obsoleta, renomeação, reversão,
exportação e transferência. O registro não autentica o publicador.
A promoção normativa de ai-graph-patch e a distribuição estável continuam
sujeitas a revisão própria.
