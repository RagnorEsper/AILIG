# M9 — Independência operacional do pacote

Após verificar o SHA-256 do ZIP por uma fonte confiável e instalar o pacote,
execute fora do checkout, usando o caminho absoluto da instalação como PREFIX.

```sh
python -I PREFIX/bundle.py independence PREFIX
```

O comando também integra o teste `smoke`. O relatório `ailig.independence/0.1`
registra hashes das ferramentas e resultados. Compare relatórios da mesma
instalação. O hash do relatório permite detectar diferenças, sem autenticar a origem.

| Etapa | Dependências | Evidência |
| --- | --- | --- |
| Construção do pacote | checkout, Rust/Cargo, linker do alvo e Python | ZIP e manifesto |
| Instalação e verificação | Python e biblioteca padrão | conferência de hashes |
| Criação, diagnóstico, correção e build | ailig e ailig-graph, bibliotecas do sistema | erro de nome, selo vencido, teste com 43, correção e dois builds idênticos |
| Execução sem fontes | ailig e artefato JSON | retorno 42 e rejeição de hash adulterado |

O processo Python coordena a prova. Os subprocessos recebem somente os dois
binários no PATH e um diretório temporário. Isso não impede acesso por caminho
absoluto ou à rede. O JSON exige o runtime AILIG. O teste de ELF é separado.

## Matriz observada

Na [execução 50101793756](https://github.com/RagnorEsper/AILIG/actions/runs/50101793756)
da revisão 54b924ad, ambos os alvos passaram duas vezes sem checkout.
A inspeção local dos ZIPs conferiu os hashes dos relatórios, pacotes e
executáveis usados no ciclo. Os relatórios incluem importações diretas dos
quatro binários e do oráculo numérico.

| Alvo | Ambiente testado | Dependências observadas |
| --- | --- | --- |
| [Linux GNU](m9/x86_64-unknown-linux-gnu.json) | Ubuntu 24.04 x86_64 | glibc 2.39 em ailig e ailig-validator, libgcc_s.so.1, libm e carregador ELF |
| [Windows MSVC](m9/x86_64-pc-windows-msvc.json) | Windows Server 2022 x64 | kernel32, ntdll, ws2_32 e api-ms-win-core-synch-l1-2-0 |
| Windows GNU | sem validação | não declarado |

O maior símbolo GLIBC importado delimita a compatibilidade desses binários.
A inspeção não estabelece a versão mínima do sistema operacional nem detecta
todas as dependências transitivas. A etapa inspect usa GNU objdump no Linux.
O [guia instalado](../ailig/spec/M9_INSTALLED_GUIDE.md) cobre uso e migração.

## Auditoria do ZIP

A etapa de empacotamento do PR #9 passou em Linux GNU e Windows MSVC
na revisão edf0ea24. A nova etapa audit usa outro executor por alvo, sem
checkout, com PATH vazio para a auditoria. Confere o ZIP e o arquivo de
checksum contra o hash fornecido pelo job de construção antes de carregar
bundle.py. O relatório audit.json contém a revisão, hashes, ambiente e duas
execuções idênticas da prova. A CI pode ter Rust pré-instalado no disco.

Para repetir com uma cópia confiável da ferramenta e valores conhecidos
da construção, execute o comando abaixo.

```sh
python -I bundle.py audit PACKAGE.zip --sha256 SHA256 --target TARGET --revision COMMIT
```

A correspondência com o job de origem não equivale a uma assinatura de release.

## Recursos e execução offline

A etapa linux-runtime monta somente o ZIP, o checksum e o instalador em uma
imagem Python sem rede e verifica a ausência de rustc, cargo, git e cc no PATH.
O digest da imagem acompanha o relatório. A medição ocorre separadamente
no host Linux com cc e binutils disponíveis.

```sh
python3 -m ailig.packaging.resources PACKAGE.zip --sha256 SHA256 --revision COMMIT
```

O [registro inicial](m9/linux-resources.json) usa o pacote Linux de 54b924ad
no host local. Um processo C pequeno cria cada filho e lê wait4, evitando
atribuir a memória do controlador Python ao programa medido. São sete
amostras após um aquecimento por operação. O tempo inclui criação do processo
e I/O. O pico RSS em KiB fica nulo quando o kernel retorna zero. A CPU é
a soma de tempo de usuário e de sistema em microssegundos.

Compare medianas e picos em máquinas equivalentes, com a mesma carga e os
mesmos programas. O projeto padrão cobre check, build e exec. A prova ELF
usa m4_stack_u64. Os resultados não estabelecem limites de regressão para
programas complexos nem representam o desempenho de outros alvos.

## Comparação de programas com desvios

O perfil 0.2 gera três programas estruturados com 8, 32 e 64 lançamentos.
Cada lançamento atualiza um saldo, escolhe uma de duas taxas e reúne os
caminhos no próximo bloco. Os 26, 98 e 194 blocos são explícitos no fonte.
O cálculo em Python fornece os resultados esperados de 34, 38 e 37.
A medição verifica cada execução e a repetibilidade do hash de cada build.

Para comparar dois ZIPs no mesmo host, salve a saída do primeiro comando
de medição em base.json e acrescente `--baseline base.json` ao segundo.
O relatório divide cada medida atual pela anterior. A ferramenta exige
o mesmo modelo de CPU, kernel, libc, fonte e resultado esperado. Confere
as sete amostras e recalcula as medianas e máximos antes da divisão.

A [base 54b924ad](m9/ledger-base.json) e a [revisão eaddd086](m9/ledger-current.json)
produziram artefatos idênticos nos três tamanhos. O código Rust permaneceu
igual entre as revisões. Mesmo assim a mediana de check com 64 lançamentos
variou cerca de 16%. Uma única comparação sequencial não demonstra regressão.
Repita em ordem alternada e controle a concorrência antes de fixar limites.

Na [execução 50105543704](https://github.com/RagnorEsper/AILIG/actions/runs/50105543704),
o pacote eaddd086 passou na auditoria e conformidade numérica sem rede.
A [evidência Linux](m9/linux-offline.json) inclui o digest da imagem e o
relatório de recursos do host. O workflow fixa essa imagem para as próximas
execuções. Revalidar o pacote ao atualizar a imagem. Windows MSVC continua
com auditoria sem checkout em executor hospedado.

## Conformidade instalada de inteiros

O comando `python -I PREFIX/bundle.py conformance PREFIX` também executa
181 transações com o ailig-validator instalado. A cobertura inclui 20 limites
válidos, 140 operações e 21 literais inválidos de 8 a 128 bits. Os três
casos de agregados do corpus original permanecem nos testes de tipos.

Para atualizar a referência após uma mudança semântica revisada, execute
`python -m ailig.packaging.integer_reference` no checkout. A geração confronta
a execução Python com os valores, falhas aritméticas e rejeições esperados.
A instalação compara cada transação Rust completa com o hash canônico da
referência, incluindo os diagnósticos e o mapa de origem. Os testes regeneram
a referência sem reescrever o arquivo. Esta prova não cobre todos os perfis.

## Tipos estruturados e Unicode

A suíte instalada inclui mais 70 transações. São 5 programas básicos adaptados
para blocos explícitos, 4 casos de operações algébricas e propagação de Result,
27 casos de argumentos válidos e inválidos e 34 conversões e comparações de
caracteres. O total de 251 transações inclui os 181 casos de inteiros.
As campanhas de ponto flutuante são contabilizadas separadamente.

Para reproduzir a referência execute `python -m ailig.packaging.typed_reference`.
Cada argumento recebe o identificador de tipo do parâmetro de entrada. A
referência verifica os valores ou o código invalid_arguments antes de gerar
o hash da transação completa. O validador Rust instalado deve reproduzir
esse hash. Os relatórios ailig-installed por alvo vinculam o resultado à
revisão e ao SHA-256 do ZIP.

## Memória e concorrência

A revisão 110ac66 teve os 251 casos anteriores confirmados nos relatórios
de Linux GNU e Windows MSVC. A nova suíte acrescenta 45 casos dos simuladores
de dispositivos, DMA, interrupções, filas e MMU. Os 25 casos válidos exigem
igualdade do hash do recibo completo entre Python e Rust. Os outros 20 exigem
rejeição estruturada com saída 2. A entrada canônica de cada caso também é
verificada. Para regenerar a referência use
`python -m ailig.packaging.memory_reference`.

O pacote Linux inclui ainda o modelo Python de memória compartilhada.
São 16 casos com duas tarefas, quatro pares de valores e execução com e
sem barreira nos modelos SC e x86-TSO. São conferidos os resultados finais
e as contagens por resultado em 704 escalonamentos simulados. Não há medição
do escalonador do sistema operacional ou de hardware concorrente nesta prova.

## Efeitos e chamadas nativas

A revisão f52bdcdc passou nos 45 casos de memória nos dois alvos e nos
704 escalonamentos simulados no Linux. A suíte instalada acrescenta 31
verificações de relógio, leitura e criação de arquivos em diretório temporário.
Ela cobre permissões ausentes e incorretas, aprovação explícita, conflito
sem sobrescrita e reprodução de recibos fixos e capturados. Verifica também
a rejeição de alterações no resultado, identidade do artefato e campos do
recibo mesmo após recalcular o hash externo. O teste de leitura remove o
arquivo antes da reprodução. O de criação confirma que reproduzir o recibo
não recria o arquivo.

No Linux x86-64, native-smoke chama quatro vezes o objeto ELF do exemplo
m4_stack_u64 com valores de 64 bits, incluindo zero, o bit mais significativo
e o máximo sem sinal. O chamador verifica o retorno completo em RAX, o
alinhamento inicial, a preservação de RBX, RBP, R12–R15 e RSP e a flag de
direção limpa. A prova cobre essa assinatura escalar. Argumentos agregados
e outras convenções de chamada exigem testes específicos.

## Agregados na ABI de referência

No Linux x86-64, o teste native-smoke também monta a rotina de referência
[do M3](fixtures/ailig_m3_aggregate_call.s) com um segundo chamador. A prova
exercita a convenção proposta em assembly. O backend escalar continua sem
geração geral de chamadas com agregados.

São 27 combinações válidas de campos u8, u16 e u8 em uma cópia alinhada
somente para leitura. Cada chamada verifica os 16 bytes do retorno option
no endereço passado em RDI, incluindo o preenchimento. Quatro registros
com preenchimento inválido e dois índices de dispatch fora da tabela devem
ser rejeitados sem escrever no destino. Duas palavras de guarda delimitam
o retorno. O relatório inclui os hashes da rotina de referência e do ELF.

A suíte de regressão injeta oito alterações na rotina de teste para verificar
se o chamador detecta escritas parciais, alterações das guardas, escrita
após erro, extensão incorreta e aceitação de preenchimento inválido.

## Emissão nativa de registros no Linux x86-64

O emissor aceita funções freestanding sem efeitos, cada uma com um bloco, um
parâmetro de registro e retorno por endereço oculto. Cada registro contém
de 1 a 32 campos de tipos u8, u16, u32, u64 ou outros registros. Entrada e
saída admitem até 4096 bytes cada, respeitados os limites do sistema de tipos.
A função pode encadear record.get e record.make, devolver um subregistro
ou construir uma opção de inteiro ou registro com option.some ou option.none. O layout
vem de physical_layout_0_4. Use --source e --terminal-traps com a ABI M3.
Não há suporte nesta extensão para chamadas entre módulos,
opções dentro de registros, cálculos intermediários ou despacho indireto.

O chamador fornece buffers distintos, acessíveis e com vida útil válida.
O código verifica endereços nulos, alinhamento, sobreposição e preenchimento
da entrada antes de escrever. Falhas provocam UD2. O resultado tem padding
e bytes inativos zerados. Essas verificações não comprovam que o endereço
está mapeado ou que o buffer tem o tamanho declarado.

O teste instalado compila duas vezes cada exemplo, compara os objetos e
executa quatro chamadas por programa, com entrada somente para leitura
e guardas no retorno. Os casos planos são [reordenação](../ailig/examples/m9_record_copy.ailig),
[presença](../ailig/examples/m9_record_option.ailig) e
[ausência](../ailig/examples/m9_record_none.ailig). A evidência aparece em
abi.compiled_records, separada da rotina de referência do M3.

Os quatro casos adicionais exercitam [reconstrução](../ailig/examples/m9_record_nested.ailig),
[projeção direta](../ailig/examples/m9_record_project.ailig),
[opção com registro](../ailig/examples/m9_record_wrapped.ailig) e
[opção vazia](../ailig/examples/m9_record_empty.ailig).

## Chamadas diretas com registros

Uma função pode também encadear exclusivamente chamadas puras locais. A
primeira recebe o registro de entrada, cada chamada seguinte recebe o
resultado anterior e a última entrega o retorno da função. Cada etapa recebe
um registro. A opção só pode ser o resultado final. O compilador emite
chamadas diretas, conserva o endereço de retorno oculto e alterna duas áreas
alinhadas na pilha. O limite de 4096 invocações por entrada inclui chamadas
repetidas ao mesmo auxiliar. O limite de profundidade do módulo continua
valendo. Combinar projeções e chamadas no mesmo bloco ainda não é suportado.

Os exemplos de [sequência](../ailig/examples/m9_record_calls.ailig) e
[chamada aninhada](../ailig/examples/m9_record_chain.ailig) completam nove
programas e 36 chamadas de entrada no pacote. A suíte compara 192 execuções
com o interpretador, confere as instruções de chamada na desmontagem e
verifica rejeições por UD2.

## Conferência conjunta dos pacotes

O job candidate baixa os 11 artefatos da mesma execução do workflow de
pacotes. Confere os dois ZIPs contra os hashes fornecidos pelos jobs de
construção, repete a inspeção ELF e PE e cruza os relatórios de instalação,
auditoria, aritmética nativa, execução offline e recursos. Também confere
os avisos do projeto, os textos de licença do inventário Cargo e os arquivos
de referência usados nas provas. Para LICENSE, NOTICE, Cargo.toml e Cargo.lock
no Windows, admite a conversão integral de LF para CRLF na comparação com o
checkout Linux. Os hashes dos arquivos distribuídos usam os bytes originais.

O [primeiro relatório](m9/candidate-a7c0a00.json) foi gerado localmente sobre
os artefatos da [execução 50173263748](https://github.com/RagnorEsper/AILIG/actions/runs/50173263748)
da revisão a7c0a00. Para reproduzir, mantenha uma pasta por artefato com
o nome original e use os hashes da construção e a revisão completa.

```sh
python3 -m ailig.packaging.candidate evidence --revision COMMIT --run-id RUN_ID --linux LINUX_SHA256 --windows WINDOWS_SHA256
```

O relatório registra os hashes dos pacotes e das evidências. O estado
verified-unsigned mantém release_ready falso. O identificador da execução e
a revisão são entradas fornecidas pelo chamador. O relatório não autentica
o publicador. Faltam assinatura de distribuição e revisão das dependências
de execução, incluindo os componentes do toolchain Rust.

### Verificação offline de assinatura destacada

No checkout com OpenSSL 3, forneça a chave pública Ed25519 bruta em 64
dígitos hexadecimais minúsculos e o commit completo por canal confiável
independente do pacote. A assinatura binária de 64 bytes cobre os bytes
exatos do JSON, incluindo a quebra de linha final. O ZIP é conferido pelo
SHA-256 registrado para o alvo no relatório assinado.

```sh
python3 -m ailig.packaging.signature candidate.json candidate.sig pacote.zip --target x86_64-unknown-linux-gnu --revision "$COMMIT" --public-key "$PUBLIC_KEY"
```

Para Windows, use o alvo x86_64-pc-windows-msvc. A verificação autentica
o relatório em relação à chave fornecida. Ela não repete a auditoria das
evidências. A CI usa chaves descartáveis nos testes. O relatório original
permanece verified-unsigned e a saída mantém release_ready falso.

### Controle de dependências diretas

O [candidato d47975f](m9/candidate-d47975f.json) foi recalculado localmente
com os artefatos da [execução 50179827293](https://github.com/RagnorEsper/AILIG/actions/runs/50179827293).
A coleta compara o formato, as bibliotecas importadas e, no Linux, a maior
versão de símbolo GLIBC por executável com os relatórios de referência
`docs/m9/x86_64-*.json`. Mudanças exigem revisão do relatório de referência.
Os cinco executáveis de cada alvo coincidiram. No Linux, a maior versão
observada foi GLIBC_2.39. A inspeção não cobre bibliotecas carregadas
dinamicamente em execução, dependências transitivas ou componentes
estáticos do Rust. A revisão de distribuição continua aberta.

### Dependências indiretas de carregamento

Cada job nativo produz `closure.json` no artefato `ailig-installed-<alvo>`.
A coleta percorre as importações das bibliotecas do sistema até esgotar
o grafo. No Ubuntu usa objdump e o diretório multiarch x86-64. No Windows
usa llvm-readobj, System32 e a resolução nativa dos contratos de API.
O candidato confere as raízes com a inspeção independente dos ZIPs,
exige todos os nós alcançáveis e registra o hash dos relatórios.
A evidência vale para o host identificado. Importações adiadas, plugins,
cargas dinâmicas opcionais e componentes estáticos ficam fora deste teste.

#### Revisão concluída em 82a57f9

A [execução 50185312407](https://github.com/RagnorEsper/AILIG/actions/runs/50185312407)
passou nos oito jobs. O [candidato](m9/82a57f9/candidate.json) foi reproduzido
byte a byte com os artefatos baixados. Os hashes em evidence_sha256
identificam os dois relatórios de dependências.

- [Linux](m9/82a57f9/ailig-installed-x86_64-unknown-linux-gnu/closure.json)
  com glibc 2.39. As quatro bibliotecas já eram diretas. Nenhuma adicional.
- [Windows Server 2022](m9/82a57f9/ailig-installed-x86_64-pc-windows-msvc/closure.json).
  Os 111 nomes de importação correspondem a cinco DLLs. O contrato
  api-ms-win-core-synch-l1-2-0.dll aponta para kernelbase.dll. Apenas
  ailig e ailig-validator acrescentam uma DLL exclusivamente indireta,
  rpcrt4.dll via ws2_32.dll.

Nenhuma referência ordinária ficou sem resolução nos dez executáveis.
O campo runtime_review do inventário Cargo permanece pendente para
a revisão mais ampla dos componentes estáticos e do ambiente de execução.

### Componentes estáticos e cargas opcionais

Cada build nativo grava um mapa por executável e resume as contribuições
de arquivos e objetos identificadas pelo vinculador em `runtime.json`.
O relatório inclui versão do compilador e hashes dos mapas e executáveis.
Os pacotes incluem os avisos da biblioteca padrão do Rust em
`metadata/rust` e o inventário Cargo com versões, fontes e licenças.
O mapa não atribui individualmente código incorporado por otimizações.

A CI observa a inicialização de bibliotecas com LD_DEBUG no Linux e eventos
de carga de DLL do próprio processo de teste no Windows. Exercita check,
diagnóstico de grafo, soma de ponto flutuante e o oráculo nativo. O candidato
compara os hashes com o grafo transitivo de cada ferramenta e lista cargas
adicionais em additional_loads. O resultado se limita às rotas exercitadas.

#### Revisão de 5ed4010

Os oito jobs da [execução 50192327415](https://github.com/RagnorEsper/AILIG/actions/runs/50192327415)
passaram. A coleta local com os ZIPs e relatórios baixados reproduziu o
[candidato](m9/5ed4010/candidate.json) byte a byte.

- [Linux](m9/5ed4010/ailig-installed-x86_64-unknown-linux-gnu/runtime.json)
  registrou 37 entradas estáticas distintas, incluindo os objetos de
  inicialização de libc6-dev e libgcc-13-dev. Nenhuma biblioteca adicional
  apareceu nas cinco sondas.
- [Windows](m9/5ed4010/ailig-installed-x86_64-pc-windows-msvc/runtime.json)
  registrou 25 entradas estáticas distintas, incluindo libcmt e libvcruntime
  do MSVC 14.44.35207 e libucrt do SDK 10.0.26100.0. Os cinco processos
  carregaram apphelp.dll. O grafo, a ferramenta de ponto flutuante e o
  oráculo também carregaram kernel.appcore.dll e msvcrt.dll. As três DLLs
  vieram de System32. A observação não identifica quem iniciou cada carga
  nem implica que a DLL deva ser incluída no ZIP.

A revisão técnica dessas rotas foi concluída. Redistribuição pública,
incluindo os termos dos componentes nativos e assinatura oficial, segue
separada. Mudanças de host ou de funcionalidade exigem repetir as sondas.

### Instalar, conferir e migrar

Use Python 3.10 ou posterior e uma cópia confiável do instalador fora
da instalação. Obtenha o SHA-256 esperado por um canal confiável.
Mantenha projetos, saídas e caches fora da pasta instalada.

```sh
python -I bundle.py install PACKAGE.zip PREFIX --sha256 EXPECTED_SHA256
python -I bundle.py verify-installed PACKAGE.zip PREFIX --sha256 EXPECTED_SHA256
python -I bundle.py independence PREFIX
python -I bundle.py verify-installed PACKAGE.zip PREFIX --sha256 EXPECTED_SHA256
```

O comando verify-installed compara o manifesto e os arquivos com o ZIP
verificado sem executar os binários instalados. Exige uma árvore em repouso,
sem arquivos extras, inclusive caches. Rejeita links simbólicos e pontos de
reanálise. No POSIX também confere os modos dos arquivos do pacote.
Em caso de divergência, preserve a instalação para diagnóstico e instale
novamente em outro diretório.

| Recurso | Linux GNU x86-64 | Windows MSVC x86-64 |
|---|---|---|
| CLI, projeto estruturado, diagnóstico e execução | CI Ubuntu 24.04 | CI Windows Server 2022 |
| Instalação e verificação offline | Python | Python |
| Emissão e teste de ELF nativo | GNU binutils e cc | Fora deste perfil |

Para atualizar, mantenha a versão anterior, instale em outro prefixo e
confira a revisão e o alvo retornados. Em uma cópia do projeto, rode
`ailig structured check DIR`, `ailig structured test DIR` e
`ailig structured build DIR` com a nova CLI. Compare os resultados com a
versão anterior antes de alterar o PATH. Para reverter, restaure o PATH e
use o projeto original. Os artefatos experimentais não têm garantia de
compatibilidade entre revisões.

### Ensaio de atualização e reversão no Linux x86-64

Na raiz de uma cópia confiável do projeto, use dois ZIPs do mesmo alvo
e os hashes esperados obtidos de uma fonte confiável. O ensaio executa
ambas as versões em diretórios temporários e não altera o PATH da sessão.

```sh
python -m tools.m9.migration anterior.zip atual.zip --baseline-sha256 "$ANTERIOR" --candidate-sha256 "$ATUAL"
python -m unittest tools.m9.test_migration
```

O ensaio cria um projeto com a versão anterior, testa e recompila cópias
nas etapas original, atualização e reversão. A versão nova também deve
rejeitar uma edição sem renovação do selo. Depois de remover as fontes,
cada CLI executa os três artefatos. Os casos incluem o projeto inicial e
três variações de saldo com 8, 32 e 64 operações de atualização. Uma soma
final preserva a expectativa de 42 do projeto original.

| Origem | Destino | Resultado |
|---|---|---|
| [c1a7f35](https://github.com/RagnorEsper/AILIG/actions/runs/50106408786) | [a50f52f](https://github.com/RagnorEsper/AILIG/actions/runs/50195304738) | [24 execuções com CLIs distintas](m9/a50f52f/migration-c1a7f35.json) |
| [5ed4010](https://github.com/RagnorEsper/AILIG/actions/runs/50192327415) | a50f52f | [24 execuções com a mesma CLI](m9/a50f52f/migration-5ed4010.json) |

Os quatro casos reproduziram os mesmos bytes nas três etapas. Os
[perfis de recursos](m9/a50f52f/resources.json) do segundo par medem a
variação entre execuções do mesmo binário no mesmo host. As diferenças
de tempo não demonstram ganho ou regressão de desempenho. O ensaio não
estabelece compatibilidade geral entre versões ou em outros sistemas.

A [CI de migração 50197249171](https://github.com/RagnorEsper/AILIG/actions/runs/50197249171)
repetiu a comparação c1a7f35 → a50f52f em Ubuntu 24.04 e Windows Server
2022. O relatório Linux coincidiu byte a byte com o local. O
[relatório Windows](m9/a50f52f/migration-windows-c1a7f35.json) teve apenas
as quebras de linha normalizadas. Em ambos os sistemas as CLIs tinham
hashes distintos e os quatro projetos reproduziram os artefatos. O fluxo
depende da retenção dos ZIPs nas duas execuções de origem.

### Reversão depois de editar o projeto

O [relatório Linux 0.2](m9/a50f52f/edited-linux.json) amplia o ensaio entre
c1a7f35 e a50f52f. Em cada cópia de atualização, a CLI nova altera o
resultado e renova o selo. As duas CLIs devem validar o projeto, detectar
que o teste original falha e executar o novo artefato sem fontes.
Os quatro resultados distintos permitem detectar uso de uma saída antiga.

Cada CLI deve rejeitar o hash adulterado e o esquema desconhecido com
código de saída 2. Argumentos incompatíveis devem produzir uma falha
estruturada invalid_arguments. A CI compara a parte comum de cada
relatório com a referência 0.1 da plataforma.

### Transferência de artefatos estruturados

A CI de migração exporta quatro artefatos por projeto com `--export artifacts`.
Cada host recebe o relatório e os 16 JSONs gerados pelo outro. A ferramenta
`python -m tools.m9.portable incoming PACKAGE.zip` compara os hashes com
a referência versionada e confere as identidades dos pacotes de origem e
destino antes de executar cada programa sem fontes. O teste cobre o formato
estruturado 0.3 das revisões fixadas. Nenhum ELF ou PE é transferido como
programa de teste.

### Comparação de resultados entre plataformas

O relatório portable-replay 0.2 registra duas respostas por arquivo.
A primeira usa a lista de argumentos vazia e verifica o valor esperado.
A segunda passa um argumento indevido e exige invalid_arguments na fase
arguments. Ambas devem identificar o artefato e o módulo vinculado
corretos. O [relatório local Linux](m9/a50f52f/replay-linux.json) usa
os arquivos produzidos no Windows pela execução 50198245790.

O job compare lê os relatórios dos dois destinos e verifica o conjunto
de entradas, as identidades dos pacotes e a igualdade dos resultados
JSON completos, inclusive diagnósticos e hashes. Para repetir, baixe os
dois artefatos replay-* em subdiretórios de reports com os mesmos nomes
e execute `python -m tools.m9.portable --compare reports`.

### Conferência offline dos resultados de portabilidade

A [execução 50198741765](https://github.com/RagnorEsper/AILIG/actions/runs/50198741765)
produziu os relatórios de [Linux](m9/a50f52f/replay-linux.json) e
[Windows](m9/a50f52f/replay-windows.json) e o
[resumo comparativo](m9/a50f52f/comparison.json). As quebras de linha do
relatório Windows foram normalizadas para LF.

Na raiz do repositório, com Python 3.12, execute
`python -m tools.m9.evidence`. O comando confere os 16 artefatos e as
64 respostas registradas, incluindo a identidade dos pacotes, as falhas
esperadas e o hash canônico do conjunto de resultados. A verificação
rejeita divergências mesmo quando os dois relatórios sofrem a mesma
alteração. O hash de referência faz parte do código versionado.

A [CI de conformidade](../.github/workflows/ailig-conformance.yml) verifica
os registros com `python -m tools.review` e os testes de migração. O
[workflow original](https://github.com/RagnorEsper/AILIG/blob/4d53441c678a7d61bf6280c27a93fbd0b32c5228/.github/workflows/ailig-migration.yml)
era exclusivo da branch de integração do M9. Uma nova execução dos programas
exige os pacotes originais.

### Avaliação externa da suíte distribuída

Baixe o [avaliador independente](../tools/m9/installed.py) e o ZIP da
arquitetura local. Use uma fonte confiável para o avaliador e para o
hash e a revisão esperados. Em uma pasta vazia, com Python 3.12, execute

```sh
python -I installed.py PACKAGE.zip --sha256 EXPECTED_SHA256 --revision COMMIT
```

O avaliador usa apenas a biblioteca padrão do Python. No Linux GNU x86-64,
o teste de ELF exige também cc e GNU binutils. O Windows MSVC x86-64
executa o conjunto portátil. A suíte usa uma instalação descartável,
confere a identidade do ZIP antes de carregar o instalador e executa
smoke, conformance e, no Linux, native-smoke. Verifica a árvore instalada
antes e depois, removendo apenas caches de bytecode de módulos instalados
na cópia temporária. O JSON de saída inclui cobertura e relatórios.
O teste não substitui a suíte de desenvolvimento do repositório.

### Aceite técnico experimental

O [registro de aceite](AILIG_M9_ACCEPTANCE.json) identifica os ZIPs
de a50f52f. Os [testes gerais](https://github.com/RagnorEsper/AILIG/actions/runs/50195305008)
e a [construção](https://github.com/RagnorEsper/AILIG/actions/runs/50195304738)
passaram nessa revisão. A [avaliação externa](https://github.com/RagnorEsper/AILIG/actions/runs/50200525715)
usou o avaliador de ebad940 em dois jobs sem checkout. Consulte os
relatórios de [Linux](m9/a50f52f/external-x86_64-unknown-linux-gnu.json)
e [Windows](m9/a50f52f/external-x86_64-pc-windows-msvc.json).

Execute `python -m tools.m9.acceptance` na raiz para conferir o candidato,
os 17 arquivos de evidência da construção, as duas suítes externas,
os perfis de recursos e a comparação de portabilidade. O comando usa os
registros versionados. Para repetir as execuções são necessários os ZIPs.

O aceite se limita à suíte e aos alvos acima. A concorrência simulada e
a ABI ELF foram exercitadas no Linux. Windows GNU, estabilidade pública,
assinatura oficial e aprovação de redistribuição não fazem parte do aceite.
