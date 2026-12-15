# ADR-0008: alvo inicial de sistemas e ordem dos backends

Status: aceita como direção de projeto em 2026-11-01; implementação e promoção
pendentes. Não define uma ABI executável nem altera a semântica congelada.

## Contexto

O [Charter](../spec/CHARTER.md) exige uma linguagem capaz de escrever kernels,
drivers e programas; esses produtos não são a entrega da linguagem. O plano ativo
[M0–M11](../../AILIG_RESEARCH_AND_ROADMAP.md) distingue interpretadores reais de
geração de código ainda ausente. A sequência anterior da arquitetura fazia Wasm e
aplicações Linux precederem freestanding, sem que essa dependência fosse necessária
ao objetivo final esclarecido pelo usuário.

Precisamos escolher um alvo limitado para fechar contratos verificáveis, em vez de
prometer todo hardware ou permitir que o backend determine a semântica da AILIG.
Escolher o alvo não significa que já possuímos compilador, ABI, drivers ou kernel.

## Decisão

### Primeiro alvo de geração de código de sistemas

Adotar `x86_64-unknown-none` como identificador inicial de trabalho: arquitetura
x86-64, little-endian, representação de ponteiro de 64 bits e objetos/imagens
ELF64, sem dependência de um sistema operacional no programa final. A identificação
é uma escolha da AILIG; não importa automaticamente configurações ou garantias de
um target homônimo de Rust, LLVM ou outra ferramenta.

A direção da convenção de chamadas será baseada na família System V AMD64, com
contrato AILIG explícito para as restrições de sistemas. Não alegar compatibilidade
integral com SysV nem derivar a ABI apenas do triple. O marco M3 deve especificar
e testar diferenças, layout, passagem/retorno de valores e fronteiras de execução.

O alvo inicial não usará red zone. Também não admitirá uso implícito de SIMD,
x87 ou registradores de ponto flutuante até existir contrato de preservação de
estado e de entrada/saída de interrupções. Operações `reproducible-soft` podem ser
baixadas por operações inteiras ou suporte auditado, sem violar essa restrição.
Uma assinatura ou operação ainda sem lowering válido deve ser recusada, sem
delegação silenciosa ao ABI de floats ou a uma biblioteca do host.

Essa política conservadora permite avaliar preservação de estado explicitamente;
não define nem exige um escalonador ou troca de contexto de produção. Novas features
de CPU, SIMD e políticas de estado exigem contrato, corpus e promoção próprios.

Um emulador com configuração de máquina/CPU fixada pode comprovar fixtures de
freestanding. Essa evidência não equivale a suporte ao computador real do usuário,
a todos os dispositivos x86-64 ou a ambientes de firmware ainda não especificados.

### Host de bootstrap e alvo final são independentes

Python/Rust e pacotes Windows/Linux atuais continuam sendo ferramentas e oráculos
do bootstrap. Um executável nativo da toolchain não prova que um programa AILIG
foi compilado para código de máquina.

O compilador poderá rodar em um host suportado e gerar artefatos para o alvo
freestanding. LLVM, Cranelift, outro backend ou ferramentas de ligação podem ser
usados com versões/configurações fixadas e evidência de lowering. Esta decisão
não escolhe uma dependência de implementação nem requer instalar ferramentas.

O programa freestanding final não terá OS externo, libc/POSIX/WASI, GC, scheduler
ou allocator obrigatórios. Rotinas mínimas de suporte geradas ou ligadas precisam
ser especificadas, identificadas e auditadas. Auto-hospedagem é opcional.

### Sequência revista

1. Preservar interpretadores Python/Rust e conformance do núcleo `pure` como
   referência; continuar os slices hosted existentes, sem transformá-los em
   implementação de sistemas.
2. Fechar contratos de expressividade/memória necessários e o contrato versionado
   de alvo/ABI/lowering de M1–M3.
3. Implementar geração real de objetos/código de máquina para o alvo inicial,
   comparando o subconjunto interpretável com os oráculos e inspecionando a saída.
4. Ampliar lowering para operações de sistemas com contratos de memória,
   concorrência, privilégios e dispositivos, conforme M5.
5. Entregar ligação/startup/imagem freestanding e fixtures mínimas verificáveis de
   boot/dispositivo, conforme M6. São evidências da linguagem, não produtos de OS.

Wasm/Component/WASI e executáveis de aplicações Linux são trilhas opcionais que
podem oferecer validação/portabilidade; não bloqueiam esse caminho de sistemas e
não comprovam bare metal. Outros alvos podem ser acrescentados por ADR sem alterar
a semântica central. A revisão substitui somente a ordem de planejamento da seção
`Backend order` da arquitetura, preservando os demais contratos e gates.

## Contrato que M3 ainda precisa entregar

Antes de promover código de máquina, publicar um contrato versionado que fixe:

- data layout: tamanhos/alinhamentos, agregados/variantes, padding, ponteiros,
  espaços de endereçamento, endereços válidos e regras de provenance;
- calling conventions: parâmetros/retornos escalares e agregados, registradores
  preservados, pilha/alinhamento, chamadas indiretas, ausência de red zone e
  assinaturas de floats sob a política sem SIMD;
- objetos/ligação: símbolos, relocations, modelo de código, posição das seções,
  dados estáticos, entry/startup e imports/suporte permitidos;
- panic/traps, estado inicial/final e ausência de dependências hosted ocultas;
- intrínsecos e convenções de exceção/interrupção, privilégio, registradores e
  preservação de estado, incluindo os requisitos que serão fechados em M5;
- configuração de features e versão do backend/linker/emulador, identidades dos
  artefatos e testes positivos/negativos de ABI e lowering.

Essa lista é obrigação de entrega, não especificação implícita das escolhas
restantes. M3 não pode ser marcado concluído pelo triple ou pela presença de um ADR.

## Consequências

- O caminho crítico passa por semântica executável, alvo/ABI, máquina real e
  freestanding; integração de modelo/UI e compatibilidade legado não o bloqueiam.
- O trabalho é limitado inicialmente a um alvo e subconjuntos declarados. Recursos
  sem suporte completo falham fechado; não há fallback que mude seu significado.
- Conformance do interpretador não comprova o backend: são necessários testes da
  saída, de dependências, de dispositivos e de preservação de estado no alvo.
- O freeze de 141 operações e os gaps atuais não são promovidos por esta decisão.
  Developer Preview e estabilidade continuam sujeitos aos gates existentes.
- A escolha é revisável por evidência e novo ADR. Não promete desempenho,
  segurança geral, compatibilidade de ABI ou suporte de hardware ainda não testados.
