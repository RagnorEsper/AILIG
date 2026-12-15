# ADR 0027 · Transferência de posse de buffers DMA

15/12/2026 · Candidato experimental M5.

O [programa de teste](../examples/m5_dma_trace.json) descreve dois ciclos
sobre um buffer simulado privado. Os perfis systems e freestanding exigem
memory, memory.unsafe e synchronization. A CPU possui o buffer no início.
O dispositivo só acessa o buffer após submit.release e antes de
complete.release. A CPU precisa de reclaim.acquire para recuperar a posse.
Essa transição incrementa a época. Cada passo exige a época atual e uma
conclusão antiga é rejeitada mesmo em uma transferência posterior.

No modo coerente ambos observam a mesma memória em suas respectivas fases.
No modo não coerente, clean copia o buffer inteiro para a visão do dispositivo
e congela o acesso da CPU até a transferência. Após a conclusão, invalidate
atualiza a visão da CPU antes da retomada. Essa política conservadora vale
também para transferências unidirecionais e preserva bytes não modificados.
O dispositivo só lê em to-device, só escreve em from-device e pode fazer
ambos em bidirectional. Acessos de 8, 16, 32 e 64 bits usam little-endian,
alinhamento natural e deslocamentos em bytes.

São aceitos de 1 a 4.096 bytes iniciais e até 1.024 passos, em JSON canônico
de até 1 MiB. Uma execução precisa concluir pelo menos um ciclo e devolver
a posse à CPU. Uma violação descarta todo o recibo. O recibo inclui os
hashes do programa e da execução, eventos com a fase resultante, leituras,
número de ciclos e bytes finais.

Na raiz, após compilar o binário Rust, execute

```sh
python -m ailig.device_memory_0_4 ailig/examples/m5_dma_trace.json
ailig/validator-rs/target/debug/ailig simulate-dma-0.1 ailig/examples/m5_dma_trace.json
python -m unittest ailig.tests.test_dma_memory_0_4
```

O modelo não opera dispositivos físicos. Permanecem fora do escopo a
manutenção parcial de cache, endereços de barramento, IOMMU, interrupções,
execução assíncrona real e geração de instruções nativas de DMA.
