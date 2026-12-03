# Effect Root Resolution 0.1

O operador configura uma allowlist local `identidade -> caminho absoluto`. O contexto
carrega apenas identidades. Identidade ausente ou duas identidades resolvidas para o
mesmo caminho falham. Tarefas, tickets e programas nunca fornecem caminhos ao resolver.

A configuracao persistente `ailig.operator-roots/0.1` contem o hash do contexto, o mapa
local e sua propria identidade canonica. O carregador limita o tamanho, recusa links,
arquivos nao regulares, adulteracao e, em POSIX, escrita por grupo ou outros usuarios.

O bootstrap cria uma sessao imutavel: contexto e resolucao sao carregados uma vez antes
do primeiro efeito. Alteracoes posteriores nos arquivos valem apenas para nova sessao.

`ailig.effect-session-receipt/0.1` registra hashes do contexto e da configuracao e as
identidades logicas das raizes. Caminhos do host nunca aparecem no recibo.
