# M5 · Contrato experimental de atomics u64

Alvo inicial: x86-64, endianness little-endian e RAM coerente write-back.
Uma célula ocupa oito bytes e tem alinhamento mínimo de oito bytes. A
célula começa inicializada e permanece viva até que todos os participantes
tenham terminado de acessá-la. O ambiente de execução fornece a célula à
fixture pelo primeiro argumento do ABI x86-64. Na futura integração CIR,
o verificador deverá exigir um tipo de célula atômica e preservar sua
proveniência e o efeito de sincronização.

| Operação | Ordem admitida nesta revisão | Lowering x86-64 |
|---|---|---|
| Load u64 | Acquire | MOV de memória |
| Store u64 | Release | MOV para memória |
| Fetch-add u64 | SeqCst | LOCK XADD |
| Fence | SeqCst | MFENCE |

O fetch-add devolve o valor anterior e soma módulo 2^64. O load acquire
que observa um store release na mesma célula recebe a publicação das
operações anteriores ao store. Fetch-add SeqCst e fence SeqCst
participam da ordem total exigida para as operações SeqCst. O lowering
deve preservar as fronteiras de ordenação ao introduzir otimizações.

Acesso concorrente conflitante pela interface comum é inválido. Os
participantes devem usar atomics durante o compartilhamento ou provar
ordenação e exclusividade antes de qualquer acesso comum. Volatile terá
contrato próprio. MMIO, DMA, outros tipos de cache, células desalinhadas
e outras combinações de operação e ordenação estão fora desta revisão.

A fixture registra as instruções e executa contagem concorrente e
publicação release/acquire com payload atômico relaxado. A revisão 0.1
fornece uma referência de ABI e instruções. Verificação de tipos,
efeitos e ordenação no compilador permanece como trabalho do M5.
O teste de execução exercita resultados observáveis em um host x86-64.
A descrição de ordenação do alvo vem do [Intel SDM, vol. 3A](https://cdrdv2-public.intel.com/874240/325462-090-sdm-vol-1-2abcd-3abcd-4.pdf).

Execute: `sh docs/fixtures/check_ailig_m5_atomic_u64.sh`.
