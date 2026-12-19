# M5 · Extensão x86-64 de plataforma 0.1

O dialeto de destino `ailig.platform/0.1` usa JSON canônico de até 1 MiB.
O [exemplo completo](../examples/m5_platform.json) enumera as assinaturas.
O operador concede cada capacidade fora do programa. A lista de intrínsecos
seleciona as funções exportadas. O traço opcional de até 4096 passos é uma
fixture de simulação, não um ponto de entrada executável. O compilador Python
valida os dois antes de emitir. O recibo vincula fonte, traço, ferramenta e objeto.
O catálogo fechado rejeita campos extras, identificadores livres, alterações de
tipo, capacidades ausentes, duplicatas e efeitos diferentes do conjunto fixo.

```sh
python -m ailig.platform_memory_0_4 ailig/examples/m5_platform.json \
  --grant mmio --grant volatile --grant port --grant dma --grant cache \
  --grant mmu --grant irq --grant trap --grant context
python -m unittest docs.fixtures.test_ailig_m5_shared.PlatformTests
```

Para emitir, acrescente `--emit platform.o --assembler /usr/bin/as --sha256 DIGEST`
com o digest SHA-256 previamente aprovado pelo operador. A saída é ELF64 ET_REL
com símbolos prefixados por `ailig_`. A autoridade controla a emissão. O chamador
externo é confiável e responde por endereços, tempos de vida e privilégio.
O objeto não fornece isolamento contra um chamador nativo malicioso.

## Convenções

Subconjunto inteiro SysV x86-64, sem red zone, DF limpo, argumentos RDI, RSI,
RDX e RCX, resultado RAX nos bits baixos. Ponteiros naturais alinhados.
Um núcleo, CPL0, NXE e CLFLUSH de 64 bytes, PCID desativado, sem páginas
globais, mapeamentos comuns de kernel e sem estado vetorial. Cada função
requer as precondições da respectiva capacidade.

- Volatile e MMIO usam uma transferência de 8, 16, 32 ou 64 bits em RDI.
  MMIO exige janela UC e MFENCE antes e depois. Portas usam 0x80 fixa
  no dispositivo virtual, 8/16/32 bits. Leitura e escrita independentes por
  largura no simulador. Nenhum desses acessos garante atomicidade.
- Descritor coerente exclusivo de 24 bytes little-endian, alinhamento 8.
  Endereço de barramento u64 em 0, tamanho u32 em 8, época u32 em 12,
  estado u64 em 16. O produtor publica 1 após MFENCE. O consumidor lê
  o estado com LFENCE posterior. A política de posse, filas e sincronização
  continua no modelo DMA. Flush opera sobre uma linha exclusiva.
- PTE recebe endereço da folha u64 correspondente à página virtual de 4 KiB,
  endereço virtual canônico da página e base física válida alinhada, exceto
  na remoção. Ancestrais compatíveis, sem aliases. R e RW têm NX, RX não
  permite escrita. Atualização local seguida de MFENCE e INVLPG. CR3 exige
  raiz física válida alinhada. Sem shootdown remoto.
- Switch com IF=0 grava RBX, RBP, R12–R15, RSP e CR3 em oito palavras u64
  sem sobreposição. RSP aponta para a continuação de retorno. O novo contexto
  e ambas as pilhas de kernel permanecem acessíveis na troca de raiz.
- Gates de interrupção vindos de CPL3 com topo de pilha de kernel alinhado a
  16 e GS reservado e protegido pelo ambiente. GS:0 contém o ponteiro para
  o handler SysV sem retorno. As 22 palavras u64 em RDI são R15–R12, RBP,
  RBX, R11–R8, RDI, RSI, RDX, RCX, RAX, vetor, erro (zero sintético exceto
  #PF), RIP, CS, RFLAGS, RSP, SS. Resume exige frame íntegro do kernel
  e restaura via IRETQ. Mask devolve flags anteriores. Enable usa STI.
  Não há gates aninhados ou entrada de kernel na fixture.

## Semântica da fixture

Dois contextos com raízes 4096 e 8192 têm bancos privados de 16 frames.
Switch recebe o índice 0 ou 1 e invalida a tradução local. PTE recebe
16 × página + frame local, com frame zero para remoção. O acesso volátil
de byte usa 256 × endereço de 20 bits + byte (zero para ler). Os demais
acessos a páginas são cobertos pelo modelo MMU 0.1 em Python e Rust.

Resume com zero inicia uma vez cada usuário. Entradas 3, 14 e 32 suspendem
o usuário, salvam o frame e mascaram IRQ. O argumento de #PF injeta CR2
para uma leitura de usuário ausente. Os demais gates usam zero. O token
monotônico só retorna no contexto de origem e é consumido uma vez.
O recibo identifica contextos ainda suspensos. Saída de porta recebe o valor.
Entradas de porta, enable e mask recebem zero. As demais assinaturas são
apenas para emissão. Os endereços de código e pilha são abstratos.

A inspeção cobre o objeto e a execução local usa somente RAM comum.
Não se demonstram boot, dispositivos físicos, IOMMU, execução privilegiada,
coerência real de DMA, SMP, drivers nem conformidade completa de hardware.
