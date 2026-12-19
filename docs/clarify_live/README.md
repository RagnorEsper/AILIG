# Localização de instruções com Codex

O [compromisso](seal.txt) de `7b7c33c` fixa os 30 enunciados, a ordem e os
gabaritos antes da coleta. Cada sessão recebeu seis blocos AILIG, exemplos e
uma instrução para responder sem ferramentas. O avaliador compara a última
mensagem sem espaços nas pontas. Os gabaritos públicos ficaram fora dos
prompts. As tarefas são variações sintéticas de uma mesma família.

## Resultado interno

O [relatório](report.json) reúne 30 respostas corretas em 30 sessões distintas.
Foram dez identificações exatas, oito pedidos de módulo, seis pedidos de
outro exemplo e seis conflitos. A mediana por chamada foi 5,633 segundos
com até três processos simultâneos. Não é tempo de CPU.

Os [registros](sessions.jsonl) do Codex CLI 0.172.0-alpha.2 indicam 428.512
tokens de entrada, incluindo 11.520 em cache, e 1.068 de saída, incluindo
858 de raciocínio. O total de 429.580 inclui o contexto da CLI. Não mede
isoladamente o tamanho do código. O modelo foi o padrão do ambiente com
esforço médio solicitado. A versão do modelo não foi confirmada.

Cada processo usou um diretório vazio, sessão efêmera e sandbox de leitura.
A inicialização exigiu um diretório temporário de configuração gravável.
Uma coleta inicial do item zero foi descartada pelo leitor de eventos antes
da pontuação e repetida. Seu consumo não está nos totais. Os 30 turnos
registrados terminaram com uma mensagem cada e sem chamadas de ferramentas
registradas. Houve 120 eventos de erro intermediários. Só os tipos foram
preservados, portanto a causa e o impacto na latência são desconhecidos.

A amostra não mede geração de programas, superioridade sobre outras linguagens
ou reprodução externa. A divulgação do gabarito impede reutilizar estes
itens como avaliação inédita.

## Reprodução

Com histórico Git completo e dependências do projeto, execute
`python -m tools.clarify_live.verify` e `python -m unittest tools.clarify_live.test_pilot`.
A verificação offline confere as decisões e os totais registrados. Não
autentica os dados da CLI. Uma nova coleta opcional com
`python -m tools.clarify_live.collect nova.jsonl` consome cota e exige um
arquivo inexistente. O coletor foi ajustado após a execução para proteger
a amostra original e permitir iniciar as três sessões em paralelo.
