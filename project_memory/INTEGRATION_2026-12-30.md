# Integração do AILIG em develop

A base inspecionada foi `develop` em `919d7862e479fa2b05a30daa62435f738bdb5f8a`.
O PR [#68](https://github.com/RagnorEsper/AILIG/pull/68) reúne o desenvolvimento
para revisão contra `main` em `fc089151ea6a8f53d6a474bc60fd98aa9efd501d`.
A comparação nessa base mostrou 134 commits à frente e nenhum atrás.

## Conferência do histórico

Os 23 PRs de #45 a #67 formam uma cadeia. Conferimos, por SHA, a base
de cada PR contra a ponta anterior. O primeiro parte de main e o último
termina em `ba26be0`, ancestral de develop. As seis revisões posteriores
preservam os arquivos de contexto e o inventário gerado. O inventário
e a referência da linguagem coincidiram byte a byte com a regeneração local.

Das 72 branches examinadas, 70 estavam contidas na base ou eram idênticas.
As duas restantes foram avaliadas separadamente.

- `codex/m10-history-e77f255` termina em `e77f255`. Sua árvore Git
  `33bce0eec568e40cc1fd87bcdd3cf318fbe87d6b` é igual à de `7bdff26`,
  já integrado. Os 28 commits preservam o histórico detalhado.
- `fix/inventory-regeneration` acrescenta somente um workflow temporário
  de diagnóstico. O resultado oficial da execução 52849036154 já foi
  aplicado em `919d786`. O diagnóstico continua disponível em sua branch.

Os projetos CDBOS e CDBOS-Parallel possuem material histórico sobre AILIG.
Os caminhos atuais do bootstrap modular não foram encontrados nas cópias
consultadas. A integração se restringe ao repositório RagnorEsper/AILIG.

## Validação e promoção

Na base `919d786`, 14 dos 15 workflows de PR foram aprovados.
A [execução de bootstrap](https://github.com/RagnorEsper/AILIG/actions/runs/52849794178)
teve 13 jobs aprovados e um cancelado durante a suíte nativa, de armazenamento
e escopos. O cancelamento não comprova falha semântica nem aprovação.
Manter o PR de integração em revisão até conferir os resultados do novo
commit. Preservar o histórico das branches e manter a validação integral
do bootstrap e a reprodução independente como requisitos separados.

A [evidência do seletor 261](../bootstrap/native-module-semantics.txt)
detalha a mudança da análise semântica e os testes funcionais.

## Correção da suíte agrupada

O job cancelado reunia 46 testes. A execução local encontrou limites de
15 segundos excedidos durante a injeção de falhas. Os cinco grupos da
nova matriz cobrem os mesmos 46 testes, cada um exatamente uma vez.
Os casos comuns de alocação rodam uma vez por backend. Cada arquivo
mantém sua própria verificação de saída alocada e emprestada. A matriz
registra os nomes de cada teste e separa as reconstruções longas.
Os limites foram ampliados para essas etapas. A validação da matriz
completa continua dependente da execução do CI no novo commit.

## Isolamento da verificação por componente

Em `a6e8e27`, os demais 14 workflows passaram. O [job de armazenamento e escopos](https://github.com/RagnorEsper/AILIG/actions/runs/52879893336/job/163705761920) atingiu 60 minutos após o último registro de sucesso de `test_source_growth`. O log não identifica qual entrada estava em execução.

A nova matriz separa os seis maiores componentes e agrupa os cinco restantes em uma sétima tarefa. Cada componente registra o nome antes da leitura. A suíte local completa continua disponível com `python -m unittest -v tools.bootstrap.test_storage tools.bootstrap.test_scopes`. A divisão preserva as comparações de tokens, CIR, assembly e execução isolada opcional. A aprovação exige o CI da revisão correspondente.

## Reconstrução em diretórios independentes

Na [execução de a6e8e27](https://github.com/RagnorEsper/AILIG/actions/runs/52879893336/job/163705761993), os dois leitores da primeira cadeia tiveram o mesmo SHA-256. O limite de quatro horas interrompeu a segunda. A revisão 64f2f25 aprovou os sete grupos de fontes, o armazenamento e a reprodução via Python.

O script de reconstrução agora usa duas cadeias concorrentes. Cada estágio separa os componentes em dois grupos, escreve em arquivos exclusivos e concatena o assembly na ordem original. A etapa seguinte exige sucesso de ambos os grupos. A comparação dos manifestos e dos leitores ocorre após o término das duas cadeias. O limite de quatro horas e as verificações de saída foram mantidos. Consultar o CI do SHA candidato antes de promover.

## Integração de main e develop em 31/12/2026

A linha de trabalho passa a ser `main`. A integração preserva os 14 commits da frente SDK até `4a4510a` e os 139 commits de desenvolvimento até `824859b`. Os [25 jobs do bootstrap](https://github.com/RagnorEsper/AILIG/actions/runs/52910917666) e os outros 14 workflows do PR #68 passaram nessa revisão de desenvolvimento. A [validação do SDK](https://github.com/RagnorEsper/AILIG/actions/runs/52980704716) passou nos dois sistemas. O inventário e a referência foram regenerados após combinar as fontes. A reconstrução do leitor ainda usa o host C. O aceite do M10 e a reprodução externa permanecem pendentes.
