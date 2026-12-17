# M6 · Imagem de laboratório x86-64 0.1

O pacote Linux inclui o gerador Python, a ABI M3 e a fonte da fixture.
Execute na raiz da instalação com GNU binutils e um compilador C para o
carregador externo. Confira os binários locais antes de fornecer seus hashes.

```sh
src=examples/m5_atomic_flow.ailig
abi=metadata/ailig_m3_target_abi_0_1.json
python -m ailig.freestanding_0_1 build "$src" --abi "$abi" --output image.elf \
  --assembler-sha256 "$(sha256sum /usr/bin/as | cut -d' ' -f1)" \
  --linker-sha256 "$(sha256sum /usr/bin/ld | cut -d' ' -f1)"
python -m ailig.freestanding_0_1 inspect image.elf
python -m ailig.freestanding_0_1 smoke "$src" --abi "$abi"
```

No checkout, use `ailig/examples/m5_atomic_flow.ailig` e
`docs/fixtures/ailig_m3_target_abi_0_1.json`. O build usa a ABI inteira
de pilha do backend M4, perfil freestanding e entrada AILIG de dois u64
para um u64. O código recebe os valores estáticos 41 e 42. A fixture faz
compare-exchange e soma, devolvendo 84. A saída JSON identifica a fonte,
objetos, ferramentas, startup, script e imagem. Falhas de construção,
inspeção ou execução retornam código 1 e JSON com estágio e motivo.

## Contrato de carga

ELF64 little-endian ET_EXEC, sem intérprete, ligações externas ou relocações
pendentes. Dois PT_LOAD de alinhamento 4096. O primeiro RX inicia em
0x20000000 e contém até 64 KiB de código. O segundo RW em 0x20010000 tem
16 bytes inicializados, caixa de saída u64, 8 bytes de preenchimento e
64 KiB de pilha. O carregador fornece modo longo, mapeamentos e segmentos
planos. A entrada limpa DF, instala RSP alinhado a 16, zera BSS e pilha
antes da primeira chamada, chama a função compilada, publica RAX com
`ailig_mmio64_write` e sinaliza com `ailig_breakpoint`. Retorno indevido
da interrupção termina em UD2. TLS, alocação, scheduler e runtime externo
não são usados. A imagem não contém o carregador.

O build verifica símbolos indefinidos e relocações com nm e readelf antes
da publicação atômica. Inspect verifica o envelope de carga e identifica
os bytes por SHA-256. Não autentica código. Smoke aceita apenas a fonte
fixada por digest, reconstrói duas vezes e compara os recibos. Um processo
Linux separado carrega os bytes, preenche a região sem dados com 0xA5 e
aplica RX antes da execução. Um handler de SIGTRAP em pilha alternativa
confere RSP, a caixa em RAM e o preenchimento zerado. Nenhuma syscall do
carregador é ligada na imagem. A execução cobre o ambiente de teste em
modo usuário. Não comprova boot por firmware, troca de privilégio, MMIO
físico ou operação em placa. Não execute a imagem diretamente no shell.

## Entrada do laboratório

A construção aceita apenas módulos completos com entrada `(u64, u64) -> u64`.
O emissor verifica o módulo que vai gerar o objeto. Uma assinatura de tabela
com seletor u32 ou uma entrada especializada com células atômicas é rejeitada
antes da publicação. Esses objetos continuam disponíveis para outros chamadores.
