# Decisões

Reutilizar regiões por fase. No modo 5 do plano 192, as posições 3 e 4 contêm strings e nós somente para leitura. O banco ocupa a posição 7. Só a posição 2 pode crescer. A chamada seguinte retira essas vistas, permite cinco donos e usa o mesmo estado de seis palavras. Em falha de instrução, retomar apenas o encerramento com combustível reservado. O efeito 11 compara os bytes dentro do plano.

Emitir cada corpo no destino pendente e guardar o início como deslocamento. O plano 135 pode realocar a região durante a inserção do resumo. O plano 265 usa um único conjunto de descritores selados e até dez índices. Para a quantidade variável de assinaturas e blocos, o plano 266 intercala índices de intervalos de bytes e mantém a ordem das chaves iguais. V3 permite leitura de bytes e libera o espaço temporário na saída normal e em erro. O código portátil continua como referência independente.

Resolver a família de cada regra antes de emitir as instruções. A ligação estática identifica o módulo de destino. AILIG trata os campos e o resultado. Planos sem propriedade de memória usam `ailig_word_machine_fixed` com as verificações da máquina existente. Reservar V5 e V6 com provedor para chamadas que precisam de regiões próprias. Preservar a distinção entre o despacho de regras puras e a execução dos efeitos do compilador.

Separar reconstrução hospedada e prova sem C. A primeira mantém os oráculos e a semente M9. A segunda usa apenas as fontes necessárias após a semente, remonta o objeto e falha se faltar uma entrada. Redução de símbolos e paridade funcional são evidências complementares. A [auditoria de dependências](AUDITORIA_HOST_2027_01_02.md) registra os critérios e os limites.

A revalidação lê o CIR privado antes de expor o comprimento ou transferir o ponteiro. O plano 243 usa uma região de metadados e uma região somente de leitura para o conteúdo. O chamador pode emprestar memória, cujos bytes continuam indefinidos em caso de erro. O descritor do chamador permanece intacto em falha. O modo de revogação foi retirado.

O plano 264 compõe 129, 130, 124 e 204. As seis regiões V5 representam linha temporária, funções, blocos, agenda, fonte e estado. A agenda e a fonte são somente leitura. AILIG controla o cursor e o espaço da linha. O host garante a limpeza residual em interrupções. Manter a implementação portátil como referência diferencial e avaliar o avanço pelos ciclos de controle removidos e pelos símbolos restantes.

Nos planos 196 e 197 a região 5 vazia preserva a consulta individual. Em lote, a primeira posição contém o cursor e as demais guardam deslocamentos na mesma tabela de strings. Os resultados permanecem privados até a validação completa do módulo.

## Decodificação e emissão de módulos — 2026-12-31

O plano 134 usa oito regiões V5. O primeiro percurso grava os intervalos privados das funções. O segundo lê os eventos compactados para contar as operações. O plano 256 verifica os intervalos antes de expor ponteiros. Na leitura CIR, os modos 2 e 3 do plano 134 recebem as linhas hierárquicas de 96 bytes. O modo 2 dimensiona a arena e grava intervalos e nomes das funções. O modo 3 grava os nomes e aridades dos blocos. O plano 255 permanece para os testes de crescimento.

O registrador 15 do plano 134 ativa a gravação do cabeçalho com permissões separadas para nome e indicadores. A arena permanece fora das regiões concedidas.

O modo 3 do plano 244 usa a região 0 como destino V5 e a região 1 como entrada imutável. Apenas CR seguido por LF é removido. O comprimento inclui o LF final e exclui o NUL.

O registrador 9 do plano 192 seleciona continuação (0), área escalar (1) ou módulo (2). A inicialização usa uma região V5 vazia. O cabeçalho de 128 bytes recebe a capacidade no deslocamento 68, limitada a 64 funções.

Transferir a arena de blocos antes de liberar o módulo que contém seu descritor. A máquina V6 verifica as quatro regiões antes de executar a liberação conjunta.

O cursor do plano 192 registra a próxima fase antes da execução do efeito. Em caso de erro, a resposta tem precedência e encerra o programa sem publicar o resultado. A máquina V1 verifica os limites em cada leitura e escrita.

No plano 134 o byte superior representa o índice da operação em SRC_LET ou o seletor do plano 204 em terminadores. Os deslocamentos e comprimentos das linhas são preservados.

O plano 262 recebe os hashes em posições de 65 bytes. O adaptador só publica os tipos quando o bloco inteiro foi resolvido. O plano 263 lê a arena imutável e produz uma sequência ordenada por função, incluindo o fechamento da fonte ou a inserção do hash do corpo CIR. O adaptador confere os índices antes de aplicar os efeitos. Os planos 193 e 92 continuam disponíveis para consultas individuais e comparação.

## Integração em develop — 2026-12-30

O seletor 261 trabalha diretamente sobre a arena de blocos. Depois da leitura de cada par de metadados, a posição já consumida pode armazenar a ordem de alocação. Essa reutilização evita uma nona região e mantém os alvos restritos à função atual.

M10 segue aberto com três imports C. Ver [integração e CI](INTEGRATION_2026-12-30.md) e [evidência funcional](../bootstrap/native-module-semantics.txt).

O [diretório de ADRs](../ailig/adr) é a referência. Para esta etapa, leia o
[ADR 0022 sobre memória](../ailig/adr/0022-typed-memory-cir-and-source.md) e o
[ADR 0023 sobre origens e admissão](../ailig/adr/0023-value-origin-and-scalar-admission.md).

Para o M5, consulte o [ADR 0024](../ailig/adr/0024-atomic-stack-flow.md).

O [ADR 0025](../ailig/adr/0025-shared-sc-oracle.md) delimita o modelo de compartilhamento SeqCst.

## Autonomia e evidências

- Conservar a semente M9 identificada e auditar os objetos ligados, os símbolos e as ferramentas necessárias após a semente.
- Preservar a ABI V5 e os limites de regiões durante a migração. Verificar intervalos e propriedade antes de reutilizar memória.
- Manter a otimização profunda em M10.1. Os critérios de [aceite do M10](../AILIG_RESEARCH_AND_ROADMAP.md) exigem duas cadeias limpas e reprodução independente.
- Registrar decisões duradouras aqui ou em um ADR. Os resultados de cada revisão pertencem ao [histórico](PHASE_HISTORY.md).

## Limite da API para agentes

O [SDK](https://github.com/RagnorEsper/AILIG-SDK) consome a API pública do validador. Adaptadores, autorização de execução, MCP e workspace são mantidos e testados no repositório do SDK. O núcleo não depende desses componentes.
