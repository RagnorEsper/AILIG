# ADR 0026 · Tarefas compartilhadas e dispositivos simulados

15/12/2026 · Candidato M5.

## Compartilhamento

O [programa estruturado](../examples/m5_shared_tasks.json) declara duas tarefas,
uma ou duas células distintas do tipo atomic-cell-u64-wb e inicialização
privada. A referência Python valida os efeitos memory e synchronization,
perfil freestanding, identificadores e ordens SeqCst. Cada operando escalar
usa o argumento ou o último resultado u64 da tarefa. O retorno deve nomear
esse resultado. Escrita e barreira conservam o último resultado. O CAS
exige ordem explícita de falha. Referências locais únicas, acessos comuns,
liberação e endereços fornecidos pelo usuário ficam excluídos.

A projeção gera duas fontes da ABI especializada. O [teste ELF64](../../docs/fixtures/test_ailig_m5_shared.py)
exige igualdade com as fontes compiladas e com os hashes de CIR usados pelo
[enumerador](0025-shared-sc-oracle.md). O formato experimental é independente
dos corpos de memória 0.4 existentes. O empréstimo de uma referência única
mantém as regras anteriores.

## Dispositivos

O [programa de dispositivo](../examples/m5_device_trace.json) apresenta o
formato canônico. Cada registro ocupa uma faixa privada, ordenada e alinhada
pelo tamanho natural em bytes. Os offsets são u32. Valores são inteiros
sem sinal de 8, 16, 32 ou 64 bits. Um acesso deve coincidir exatamente com
a posição, largura, família e permissão declaradas. Perfis systems e
freestanding exigem efeitos memory e memory.unsafe. A obrigação
memory.volatile-read ou memory.volatile-write documenta o sentido do acesso.
Esses campos não concedem qualquer acesso ao host.

volatile.read e volatile.write operam sobre RAM simulada. mmio.read e
mmio.write operam em registros simulados. As permissões ro, wo e rw
controlam o sentido. read-clear só admite leitura em MMIO e zera o registro
após devolver o conteúdo anterior. Cada operação produz um evento ordenado.
Não há fusão de leituras, sincronização implícita ou acesso físico.

Arquivos canônicos têm até 1 MiB, 1 a 64 registros e 1 a 1.024 passos.
O recibo inclui hash do programa, eventos, estado final por ordem de
declaração e hash do recibo. Falhas descartam a simulação inteira.

## Reprodução

Na raiz, após compilar os binários Rust, execute

```sh
python -m ailig.device_memory_0_4 ailig/examples/m5_shared_tasks.json
python -m ailig.device_memory_0_4 ailig/examples/m5_device_trace.json
ailig/validator-rs/target/debug/ailig simulate-device-0.1 ailig/examples/m5_device_trace.json
python -m unittest ailig.tests.test_device_memory_0_4
```

A execução do dispositivo tem implementações independentes em Python e
Rust. A projeção das tarefas é experimental em Python. DMA, memória fraca,
efeitos físicos e integração geral no CIR permanecem pendentes.
