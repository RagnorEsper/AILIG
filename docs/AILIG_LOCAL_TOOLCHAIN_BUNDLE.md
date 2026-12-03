# Pacote local da ferramenta AILIG

> **Revisão de 2026-12-01:** o pacote experimental da branch M2 inclui
> `examples/memory_owned_stack.ailig` e o programa CIR correspondente.
> O smoke instalado compila a fonte, executa o programa, exige resultado
> `7` e valida o recibo. No PR #2 foram preparados testes negativos de
> recibo re-hashado e fonte com membros JSON duplicados. Esses testes,
> mesmo quando aprovados, **não** concluem M2 sem seis workflows verdes
> no SHA exato e aceite formal em `docs/AILIG_M2_ACCEPTANCE.json`.
> A CLI de inventário/referência ainda precisa revalidar o HEAD.

O empacotador `ailig.toolchain_bundle_0_4` gera um ZIP local experimental com
`ailig`, `ailig-validator`, `ailig-float`, `ailig-graph`, exemplos, schemas,
contratos e metadados Cargo. Os executáveis compilados em release funcionam sem
Python, Cargo ou o checkout; Python 3.10+ é usado pelo verificador/instalador.

Na raiz de uma revisão Git limpa e com os binários já compilados:

```text
python -m ailig.toolchain_bundle_0_4 build REPOSITORIO BINARIOS PACOTE.zip --target x86_64-pc-windows-gnu --revision SHA_GIT
python -m ailig.toolchain_bundle_0_4 verify PACOTE.zip --sha256 SHA256_PACOTE
python -m ailig.toolchain_bundle_0_4 install PACOTE.zip DIRETORIO_NOVO --sha256 SHA256_PACOTE
python DIRETORIO_NOVO/bundle.py smoke DIRETORIO_NOVO
```

Use caminhos absolutos para o pacote e destino ao trabalhar fora do repositório.
O instalador exige uma pasta nova, verifica todos os arquivos e recusa traversal,
links, entradas duplicadas, inventário extra, tamanho excessivo e hashes divergentes.
Não altera PATH, registro, serviços ou configurações do Windows. O destino deve
ficar em uma pasta privada controlada pelo chamador; ele não é um sandbox contra
outros processos com permissão de modificar simultaneamente essa pasta.

O teste isolado cria um projeto e roda `new`, `check`, `test`, `fmt --check` e
`build`, além de calcular 7 no IR numérico e testar a projeção do grafo. O cwd é
uma pasta temporária; o PATH dos binários contém somente diretórios do sistema,
sem Python/Cargo/Rust do ambiente de desenvolvimento.

ZIPs gerados sobre os mesmos bytes de entrada reproduzem o mesmo SHA-256 no
mesmo runtime zlib. Isso não é uma prova de reprodutibilidade dos binários Rust
em máquinas diferentes. Hashes verificam integridade, não identidade de um
publicador. O pacote conserva o estado `local-experimental`; revisão de licenças,
notices das dependências, assinatura e promoção oficial continuam separadas.

Foi testado localmente o target Windows GNU. A workflow
`ailig-toolchain-packages.yml` prepara builds e testes isolados de Windows MSVC
com CRT estático e Linux GNU, vinculados ao commit exato do PR. Essa workflow
adicional não substitui os cinco gates de promoção e ainda precisa rodar no
servidor para fornecer evidência Linux/MSVC.

O comando `build` produz o artefato do interpretador bootstrap; geração de código
native Linux, ABI hosted completo e boot freestanding/QEMU permanecem pendentes.

## Conformance numérica independente instalada

O pacote também contém uma referência Python mínima, feita somente com a
biblioteca padrão, o corpus de 28 vetores esperados e o runner independente:

```text
python DIRETORIO_NOVO/bundle.py conformance DIRETORIO_NOVO
```

O runner verifica hashes dos arquivos instalados antes de importar a referência.
Ele compara resultados esperados e recibos Python/Rust. Quando o pacote inclui
`conformance/native-float-oracle` (com `.exe` no Windows), também executa 11352
casos contra operações nativas f32/f64; a CI empacota esse oráculo. Para criar
esse pacote localmente, passe `--oracle-binary CAMINHO` ao comando `build`.
A fonte do oráculo e o gerador de casos acompanham o pacote. A campanha não exige
Cargo nem o checkout depois da instalação. Ela cobre a extensão numérica; não
representa conformance completa dos efeitos, ABI, referências ou kernel.

A serialização canônica compartilhada foi extraída para `ailig.canonical`.
Os imports públicos antigos em `ailig.validator` continuam sendo os mesmos
objetos e classe de erro. Chaves Python que não são strings e floats escondidos
em tuplas são recusados, preservando os bytes de todos os valores JSON válidos.
O teste isolado passou também para `run` e `exec`, ambos retornando 42.
