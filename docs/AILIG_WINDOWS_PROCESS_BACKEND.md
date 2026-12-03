# Backend experimental Windows com grupo de processos próprio

`ailig.windows_process_adapter.WindowsJobProcessAdapter` une o adaptador de
processos autorizado ao mecanismo nativo `WindowsJob`. O executável absoluto é
resolvido da allowlist exata; a associação ao Job é atômica na criação e precede
o primeiro código do processo. Cada pedido tem um grupo próprio.

O chamador fornece os mesmos artefatos e signer do `RealProcessAdapter`, além de
`WindowsJobLimits(max_commit_bytes, max_active_processes, max_user_cpu_ms)`.
Não há shell, adoção de processos externos ou nova fonte implícita de autoridade.
O pedido é validado e registrado antes do spawn; replay não cria outro processo.

O objeto retornado mantém `stop`, `wait_outcome` e `cancel_outcome`. Fechar um
resultado terminal também fecha o Job, encerrando descendentes ainda ativos,
inclusive se o processo raiz já terminou normalmente. Falhas de observação ou
journal depois do spawn também limpam o grupo. Waiters usam handles duplicados
e status em cache para concorrer com o watchdog e fechamento sem usar PID como
autoridade de encerramento.

O status nativo Windows é um DWORD. O outcome portátil representa os mesmos
32 bits como i32; por exemplo, `0xffffffff` é registrado como -1. Isso evita
recusar um resultado terminal legítimo por incompatibilidade de representação.

Os contadores e limites do Job têm escopo preciso: commit de memória, quantidade
de processos e tempo de CPU em modo usuário. Eles não equivalem a RAM residente,
CPU total ou isolamento de arquivos/rede. O adaptador declara
`supports_hard_budget=False`; passar `resource_budget` ao `start` recusa o
orçamento hard completo antes de journal ou efeitos no SO. A chamada sem esse
argumento é o caminho experimental com os limites explícitos do Job, e não uma
admissão de um contrato hard de sete dimensões.

Um scheduler deve conservar essa declaração ao construir capacidade. Não deve
admitir tarefas hard apoiando-se apenas em uma observação de uso ou em um budget
declarado. O watchdog continua sendo necessário para deadlines; persistir um
contrato de prazo não cria um watchdog automaticamente.

Testes reais em Windows verificam descendentes, conclusão normal, falhas antes e
depois do spawn, concorrência com watchdog, recusa de hard budget e exit status
negativo. O baixo nível também testa pressão de memória/processos/CPU e mantém
um processo externo vivo durante o encerramento do grupo próprio.
