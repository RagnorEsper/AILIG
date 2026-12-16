# 0038 — Paginação, privilégios e falhas simuladas

O [exemplo](../examples/m5_mmu.json) usa JSON canônico no contrato
`ailig.mmu-trace/0.1`. Os interpretadores executam o mesmo programa.

```sh
python -m ailig.device_memory_0_4 ailig/examples/m5_mmu.json
ailig simulate-mmu-0.1 ailig/examples/m5_mmu.json
```

A máquina abstrata é privada e começa em modo supervisor. Aceita entre 1 e
4096 operações no perfil freestanding com os efeitos memory, memory.unsafe e
synchronization. Cada endereço de 20 bits seleciona uma das 256 páginas de
4096 bytes. Há 16 quadros inicialmente zerados. A simulação não altera a
memória virtual, o privilégio ou os dispositivos do hospedeiro.

## Tabela e cache de traduções

O supervisor usa map para associar page a frame com os atributos user e
rights. São permitidos r, rw e rx. Uma página e um quadro só podem integrar
um mapeamento ativo de cada vez. Protect substitui os atributos e unmap
remove a associação. O conteúdo do quadro permanece após a remoção, inclusive
quando reutilizado. O programa deve limpar dados antes de reutilizar um quadro
em outro domínio de confiança.

Cada mudança exige invalidate para a página correspondente. Até a conclusão
de todas as invalidações, a máquina bloqueia acessos, entrada em modo usuário
e retomada. Somente acessos bem-sucedidos preenchem a TLB. Todos os acessos
revalidam permissões, inclusive quando a tradução está em cache.

## Transições e recibos

Enter passa ao modo usuário e leave encerra esse trecho. Read e write operam
sobre um byte. Fetch verifica permissão de execução e lê o byte sem executar
instruções. Uma falha de usuário registra unmapped, privilege, read-only ou
no-execute, nessa ordem de precedência, e suspende a tarefa sem alterar dados.
O supervisor pode ajustar a tabela e usar resume com o número da falha.
A retomada avança para a próxima operação explícita. O programa controla
eventuais novas tentativas. Uma falha do supervisor rejeita o programa.

O encerramento exige modo supervisor, sem falhas suspensas ou invalidações
pendentes. O recibo vincula programa, eventos, contagem de falhas e hash dos
pares ordenados de índice físico e byte não nulo. A representação esparsa
omite zeros. O modelo cobre um espaço de endereçamento e uma tarefa. Emissão
privilegiada nativa, tabelas de páginas de um processador específico e troca
de contextos permanecem pendentes.
