# 2B · Contexto para reparos locais

Com o alvo informado, o seletor economizou 16.962 tokens de entrada (19,93%) em 100 solicitações. Escolheu o recorte em 43 casos e manteve a fonte completa nos 57 empates. A política compara apenas os tamanhos das duas entradas de fonte.

| Contexto | Tokens de entrada |
|---|---:|
| Fonte completa | 85.122 |
| Fonte recortada | 68.160 |
| CIR ligado | 1.022.742 |
| Projeção de uma operação | 72.272 |

O [registro por caso](tokens.json) usa o200k_base sobre o JSON canônico enviado como texto, com instrução, alvo, vínculo de versão e exemplo de falha comuns. Os 1.080 tokens das respostas de referência foram contados à parte. A projeção e o recorte contêm informações diferentes. O recorte inclui as funções completas dos alvos e as funções chamadas transitivamente, sem duplicações. Ele pode omitir código necessário para entender o defeito e serve apenas para leitura.

Foram reproduzidas 25 mutações por programa em expr, rle, store e vm. O ensaio reaplica a resposta conhecida no arquivo completo com autorização externa, verifica o recibo, compara o estado restaurado e reexecuta o exemplo. A restauração independe da capacidade de inferir a resposta a partir do contexto.

Nesta medição local não houve inferência, faturamento, localização automática do defeito ou medição de tentativas. Antes de adotar um padrão, medir tarefas inéditas entre módulos, incluindo recuperação de contexto, mensagens de sistema, ferramentas e novas tentativas por solução correta.

## Reprodução na raiz do projeto

Com as dependências Python de desenvolvimento e Node 24, execute

```sh
npm ci --prefix tools/novel --ignore-scripts --no-audit --no-fund
python -m unittest tools.context2b.test_selection
python -m tools.context2b.measure
python -m tools.context2b.prompt expr 0
```

O último comando imprime somente a solicitação selecionada. Os índices começam em zero.

## 2C · Dois operadores omitidos com nomes neutros

O recorte anterior podia incluir uma assinatura sem a decisão que encaminhava a execução ao bloco. A função completa preserva todos os caminhos internos. A seleção de vários alvos reúne suas funções uma única vez, em ordem de fonte. A autorização de edição continua individual.

| Contexto | Acertos | Entrada + saída | Raciocínio incluído na saída |
|---|---:|---:|---:|
| Fonte completa | 12/12 | 181.924 | 96 |
| Blocos | 9/12 | 178.028 | 1.520 |
| Funções | 12/12 | 177.172 | 152 |

O [registro das execuções](neutral.csv) compara 12 novas chamadas do Codex CLI com 24 controles anteriores. Cada contexto usou três repetições dos mesmos quatro programas, três exemplos e dois alvos conhecidos. A validação aplicou os operadores à fonte completa e verificou 13 casos reservados e 32 gerados por programa. Os totais incluem cache e instruções do ambiente. A diferença de 2,61% frente à fonte completa é descritiva. As rodadas ocorreram em momentos diferentes e a versão exata do modelo não foi registrada.

O piloto local anterior por bloco economizava 26,70%. O novo vínculo de contexto altera também a tokenização do identificador em cada entrada. O resultado local de 19,93% mede somente as solicitações serializadas.

## 2C · Localização entre cinco módulos

Seis chamadas independentes do Codex CLI 0.172.0-alpha.2, esforço médio, receberam a especificação e os cinco módulos completos da versão 5 do banco. Cada cenário alterou um operador sem indicar localização. A resposta exigia módulo, variável e operador correto. O limite era de duas tentativas, com aviso de falha na segunda. Todas as respostas coincidiram com o reparo de referência na primeira tentativa.

O [registro](localization.json) segue a ordem de FAULTS em [localize.py](../../tools/context2b/localize.py). O CLI reportou 97.395 tokens de entrada e saída, incluindo cache, e zero tokens de raciocínio registrados. Esse zero não mede o processamento físico. A versão exata do modelo não foi registrada.

Com o binário Rust de release compilado, execute `python -m tools.context2b.localize` para reproduzir a validação sem novas chamadas. Python e Rust concordaram nos 53 casos por cenário. Antes dos reparos, os seis defeitos afetaram respectivamente 5, 18, 14, 9, 1 e 21 casos. Após os reparos, os 318 passaram. A amostra usa nomes descritivos e um sistema conhecido. Ainda falta comparar o custo de localizar falhas combinadas com contexto parcial.

## 2C · Dois defeitos em módulos distintos

Em seis pares de mutações do banco v5, o seletor manteve o módulo principal e executou testes locais nas dependências. Incluiu implementações que falharam ou não tinham testes cadastrados. Os testes cobrem contratos específicos do banco e não recebem os índices das mutações. O recorte reteve dois ou três módulos entre cinco.

| Medida | Completo | Selecionado |
|---|---:|---:|
| Pares corrigidos na primeira tentativa | 6/6 | 6/6 |
| Prompts isolados, o200k_base | 11.824 | 6.710 |
| Entrada e saída do Codex | 97.515 | 92.764 |
| Entrada em cache, já incluída | 60.416 | 48.640 |
| Raciocínio registrado, já incluído | 0 | 11 |

Foram 12 sessões efêmeras do Codex CLI 0.172.0-alpha.2 com esforço médio e ordem de envio alternada. Cada resposta indicou os dois módulos, variáveis e operadores. A segunda tentativa usaria todos os módulos. Nenhuma foi necessária. A versão exata do modelo não foi registrada.

A economia observada foi de 43,25% no texto isolado e 4,87% no total informado, incluindo contexto do ambiente. A amostra é pequena, a utilização do cache variou e a contagem não inclui o processamento local dos testes. Os defeitos reutilizam operadores conhecidos. Falhas fora da cobertura dos testes podem exigir recuperação do contexto completo.

Com o binário Rust de release, execute `python -m tools.context2b.pairs` para conferir os [registros](pairs.json) sem chamar o modelo. A reprodução reconstrói os prompts, valida as duas respostas de cada par e testa cada conjunto distinto de fontes antes e depois do reparo em Python e Rust, com 53 entradas por par.

## 2C · Recuperação de contexto antes da inferência

Seis alterações de constantes em quatro dependências do banco v5 passaram pelos testes iniciais. Quando apenas o módulo principal permanece, o seletor executa até 40 testes adicionais sobre bytes, máscaras, índices e limites de quota. Se nenhuma dependência falhar, envia todas as fontes. Uma segunda tentativa também recebe todas as fontes.

Nos seis cenários, os testes adicionais identificaram a dependência afetada e o seletor enviou dois dos cinco módulos. Foram 12 sessões efêmeras do Codex CLI 0.172.0-alpha.2 com esforço médio, alternando a ordem dos controles. A versão exata do modelo não foi registrada.

| Medida | Completo | Recuperação |
|---|---:|---:|
| Acertos na primeira tentativa | 6/6 | 6/6 |
| Prompts isolados em o200k_base | 11.742 | 5.353 |
| Entrada e saída do Codex | 97.374 | 91.335 |
| Entrada em cache, incluída | 60.800 | 48.640 |

Economia observada de 54,41% nos prompts e 6,20% no total registrado. O custo computacional dos testes locais fica fora da medição de tokens. O CLI registrou zero tokens de raciocínio nas duas modalidades. A recuperação integral foi testada localmente, sem segunda chamada real. Os testes de limite foram definidos para o domínio conhecido. A amostra não mede generalização para outros projetos nem falhas simultâneas com cobertura parcial.

Com o binário Rust de release, execute `python -m tools.context2b.recovery` para conferir os [registros](recovery.json). Python e Rust validam 77 entradas por versão. A reprodução confirma o defeito em cada versão alterada e exige que as respostas aceitas restaurem exatamente os mesmos cinco arquivos. A versão restaurada é validada uma vez.

## 2C · Cobertura parcial e segundas tentativas

Cada cenário combinou um operador incorreto e uma constante incorreta em dependências diferentes do banco v5. Os testes iniciais detectaram apenas o operador. O seletor combinado executa os testes de limite sobre as dependências restantes mesmo após o primeiro diagnóstico. Nos quatro cenários, enviou três dos cinco módulos.

| Estratégia | Acertos iniciais | Acertos finais | Chamadas | Tokens totais | Entrada em cache |
|---|---:|---:|---:|---:|---:|
| Fonte completa | 4/4 | 4/4 | 4 | 64.952 | 36.096 |
| Interromper após o primeiro diagnóstico | 0/4 | 4/4 | 8 | 126.525 | 99.328 |
| Diagnóstico combinado | 4/4 | 4/4 | 4 | 62.558 | 48.640 |

O Codex CLI 0.172.0-alpha.2 recebeu a mesma especificação e a opção de responder MORE. Os quatro pedidos de contexto ocorreram com o diagnóstico interrompido. Cada segunda tentativa abriu uma sessão efêmera com a fonte completa e a resposta anterior. Os totais incluem todas as chamadas e o cache. Esforço médio, versão exata do modelo sem registro.

O diagnóstico combinado economizou 50,56% frente ao diagnóstico interrompido e 3,69% frente à fonte completa. Os cenários foram construídos para testar omissões e reutilizam defeitos conhecidos. Não estimam a frequência dessas omissões em projetos reais. Os testes locais adicionais não entram na contagem de tokens.

Com o binário Rust de release, execute `python -m tools.context2b.partial` para conferir os [registros](partial.json). A reprodução verifica as solicitações, as tentativas e a restauração exata dos arquivos. Python e Rust executam 77 entradas por versão, com a versão restaurada compartilhada entre os reparos idênticos.

## 2C · Variação de cobertura e tempo local

Avaliamos o seletor do commit 8304b4f sem ajustar os testes de diagnóstico aos seis novos pares de constantes. Em dois cenários as sondagens iniciais localizaram as duas dependências, em dois localizaram uma e nos demais nenhuma. Os casos foram definidos pela mesma equipe no banco v5. A avaliação externa independente permanece pendente.

| Estratégia | Primeira tentativa | Após recuperação | Chamadas | Tokens totais |
|---|---:|---:|---:|---:|
| Fonte completa | 6/6 | 6/6 | 6 | 100.690 |
| Diagnóstico combinado | 5/6 | 6/6 | 7 | 109.264 |

O seletor combinado deixou de incluir o módulo de quota no último par. O Codex pediu mais contexto e recebeu a fonte completa em nova sessão. A tentativa adicional elevou o total em 8,52% frente ao controle. Os [registros](coverage.json) incluem cache e saída do Codex CLI 0.172.0-alpha.2, esforço médio, sem identificação da versão exata do modelo.

A mediana de 30 [medições locais](coverage_time.json) foi de 196,66 ms de tempo decorrido e 196,59 ms de CPU do processo. A função `benchmark()` executa cinco repetições por cenário após aquecimento, excluindo geração de fontes, chamadas ao modelo e validação final. Valores específicos deste ambiente.

Após a coleta adicionamos uma entrada de regressão para distinguir uma gravação indevida do retorno ao estado anterior quando a máscara ignora o bit 7. A entrada só participa da validação final. Com o binário Rust de release, execute `python -m tools.context2b.coverage_eval` para reproduzir a avaliação em Python e Rust.

Quando há indicação prévia de pelo menos duas dependências afetadas, `combined(modules, min_dependencies=2)` recupera todas as fontes se localizar menos de duas. A opção passou nos testes locais dos seis pares. Seu consumo em novas sessões ainda precisa ser medido. O padrão permanece em uma dependência.

## 2C · Amostra reservada e proteção preventiva

O [gerador](../../tools/context2b/holdout.py) foi registrado no commit 4ad29ab54169527b23b22ade884cae1aceb25847 antes do sorteio. A semente aleatória e as respostas estão no [registro](holdout.json). Dois blocos de três famílias produziram seis pares novos de constantes em módulos distintos do banco v5. Cada par foi apresentado às três estratégias em ordem alternada, com no máximo duas tentativas por estratégia. As sessões foram efêmeras, sem ferramentas, no Codex CLI 0.172.0-alpha.2 com esforço médio. A versão exata do modelo não foi registrada.

| Estratégia | Acertos iniciais | Acertos finais | Chamadas | Tokens totais | Entrada em cache |
|---|---:|---:|---:|---:|---:|
| Fonte completa | 6/6 | 6/6 | 6 | 97.574 | 72.576 |
| Diagnóstico combinado | 5/6 | 6/6 | 7 | 109.490 | 85.120 |
| Mínimo de duas dependências | 6/6 | 6/6 | 6 | 94.309 | 72.960 |

O mínimo de duas dependências reduziu o total registrado em 3,35% frente à fonte completa e 13,87% frente à seleção anterior. Os totais incluem cache e novas tentativas. Só no sexto par a proteção alterou a seleção. Quando apenas um módulo foi localizado, a proteção enviou a fonte completa antes de consultar o modelo. O seletor anterior recebeu MORE e repetiu a chamada.

A amostra foi separada dos ensaios de desenvolvimento, mas usa famílias conhecidas e o mesmo sistema. O gerador e o avaliador são internos. Uma validação externa independente permanece pendente. A proteção continua opcional e pressupõe informação prévia sobre o número mínimo de dependências afetadas.

Para reproduzir sem inferência, compile o binário Rust de release e execute `python -m tools.context2b.replay_holdout`. A rotina reconstrói os prompts, verifica tentativas e contagens, restaura cada resposta aceita e compara Python e Rust em 76 entradas por versão. Testa cada defeito isoladamente, cada par e a fonte restaurada comum. A reprodução não autentica a telemetria junto ao provedor.

## 2C · Segundo sistema e vetores externos

O [sistema de símbolos](../../tools/context2b/rfc.py) tem um módulo de despacho e quatro alfabetos AILIG. As entradas e saídas de referência vêm da [RFC 4648, seção 10, S. Josefsson](https://www.rfc-editor.org/rfc/rfc4648#section-10). O adaptador Python separa os bits de entrada em grupos e trata o preenchimento. O código AILIG escolhe o alfabeto e converte o grupo no caractere ASCII. O ensaio cobre essa etapa, não uma biblioteca completa de codificação.

O seletor agora aceita explicitamente o nome do módulo principal. Seis cenários internos modificaram constantes em uma, duas ou três dependências. O modelo não recebeu a quantidade. Cada estratégia teve até duas chamadas por cenário. A segunda forneceu o código completo e a resposta anterior. O Codex CLI 0.172.0-alpha.2 usou sessões efêmeras, esforço médio e nenhuma ferramenta. A versão exata do modelo não foi registrada.

| Estratégia | Acertos iniciais | Finais | Chamadas | Tokens totais |
|---|---:|---:|---:|---:|
| Fonte completa | 6/6 | 6/6 | 6 | 96.454 |
| Seleção pelos vetores da RFC | 1/6 | 6/6 | 11 | 173.183 |
| Seleção por todos os bytes | 2/6 | 6/6 | 10 | 157.305 |
| Todos os bytes e indicação dos módulos verificados | 6/6 | 6/6 | 6 | 92.730 |

Os vetores externos não exercitam os índices 62 e 63 do Base64. A verificação adicional usa a biblioteca padrão Python como referência para os 256 bytes de cada alfabeto. A última estratégia informa ao modelo quais módulos omitidos passaram em todas as entradas do domínio. Esse aviso só se aplica à função de símbolo com domínio limitado.

Os [registros](rfc.json) somam entrada e saída, incluindo cache e repetições. A última estratégia economizou 3,86% frente à fonte completa. As duas modalidades adicionais foram exploratórias, executadas depois das primeiras. A ordem, o cache e o tamanho da amostra limitam conclusões. Os vetores são externos, mas o desenho das falhas e a execução são internos. Falta uma reprodução independente.

Após compilar o binário Rust de release, use `python -m unittest tools.context2b.test_rfc` e `python -m tools.context2b.replay_rfc`. A reprodução confere os prompts e respostas, exige restauração exata e compara Python e Rust em 1.024 entradas para cada uma das seis versões alteradas e a referência comum.

## 2C · Ordem aleatória e duração de ponta a ponta

Repetimos os seis cenários de símbolos em 12 sessões efêmeras do Codex CLI 0.172.0-alpha.2, esforço médio. Sorteamos a ordem dos cenários e qual modalidade começaria cada par, com três inícios para cada modalidade. As sessões foram sequenciais, sem ferramentas. A versão exata do modelo não foi registrada.

| Modalidade | Acertos iniciais | Tokens totais | Tempo acumulado |
|---|---:|---:|---:|
| Fonte completa | 6/6 | 96.804 | 39,30 s |
| Recorte com cobertura informada | 6/6 | 94.129 | 60,44 s |

A economia observada foi de 2,76% em tokens, com 21,14 s adicionais. O cronômetro monotônico cobre a preparação do prompt, o processo CLI, a leitura da resposta e a comparação com o reparo esperado. Não inclui a gravação do registro nem a reprodução posterior em Python e Rust. Latência do serviço e cache variam. O ensaio reutiliza cenários conhecidos e não sustenta uma preferência universal pelo recorte.

### Reutilização local opcional

Depois da coleta, medimos novamente apenas a preparação dos seis prompts verificados na mesma ordem. O parâmetro `reuse=True` permite guardar até 32 resultados em memória por nome e fonte integral de módulo folha, para o contrato fixo de 256 bytes. Uma mudança na fonte exige novo teste. Módulos desconhecidos continuam visíveis.

A preparação levou 14,84 s sem reutilização e 7,78 s com reutilização, começando com cache vazio. Os seis prompts preservaram exatamente os hashes da coleta. A redução local de 47,57% vem de uma passagem por modalidade, sem novas chamadas ao modelo. Falta medir seu efeito no tempo total.

Os [registros de sessões](timing.json) incluem semente, ordem, respostas, uso e durações em nanossegundos. As [medições locais](reuse.json) são separadas. Execute `python -m tools.context2b.timing` para recalcular os totais e `python -m unittest tools.context2b.test_timing` para verificar a ordem, a integridade dos prompts e a invalidação.

## 2C · Reutilização em sessões reais

Comparamos os mesmos seis cenários de símbolos, com e sem o cache local de verificação. A ordem dos cenários foi sorteada, com cada modalidade iniciando três pares. As 12 sessões efêmeras do Codex CLI 0.172.0-alpha.2 usaram esforço médio, sem ferramentas. A versão exata do modelo não foi registrada. Cada par recebeu prompts idênticos, conferidos por SHA-256.

| Modalidade | Acertos iniciais | Preparação | CLI | Total | Tokens |
|---|---:|---:|---:|---:|---:|
| Sem reutilização | 6/6 | 15,33 s | 45,54 s | 60,87 s | 92.730 |
| Com reutilização | 6/6 | 8,04 s | 52,80 s | 60,84 s | 92.380 |

A preparação caiu 47,57% com 10 acertos de cache e 14 verificações novas. O tempo total variou apenas 29 ms em seis pares, com três vitórias para cada modalidade. A duração do CLI inclui inicialização, rede e processamento remoto. A diferença nos tokens registrados não pode ser atribuída ao cache local, pois os textos enviados foram idênticos. Manter a reutilização opcional.

O [registro](cache_trial.json) separa os acertos locais dos tokens de entrada em cache informados pelo servidor. O teste incremental altera dois módulos, verifica uma nova avaliação por alteração e recupera as versões anteriores. O cache inicia vazio e não persiste entre processos.

### Reprodução

Na raiz do repositório, `python -m tools.context2b.cache_trial` audita os registros sem inferência. A CI executa essa auditoria. Para uma nova coleta com o Codex CLI autenticado, use o comando abaixo em um ambiente com suporte à execução em modo de leitura. A coleta consome de 12 a 24 chamadas. O caminho de saída precisa ser novo.

```sh
python -m tools.context2b.collect_cache --live-output new-trial.json
```

O parâmetro opcional `--seed` aceita a semente registrada para repetir a ordem. O coletor grava os pares progressivamente e recusa registros incompletos na auditoria. A execução por terceiros continua sendo requisito final.
