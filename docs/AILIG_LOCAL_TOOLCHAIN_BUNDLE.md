# Pacote local da ferramenta AILIG

O [M2](AILIG_M2_ACCEPTANCE.json) registra o aceite da memória estruturada.
O teste instalado ainda exige resultado 7 para o exemplo de pilha. Os
[aceites de M6](AILIG_M6_ACCEPTANCE.json) e [M7](AILIG_M7_ACCEPTANCE.json)
registram os limites da imagem de laboratório e da ABI de capacidades.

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

O workflow `ailig-toolchain-packages.yml` verifica o pacote em Windows MSVC e
Linux GNU. Em Linux x86-64, execute também
`python DIRETORIO_NOVO/bundle.py native-smoke DIRETORIO_NOVO` com GNU binutils e cc.
O comando de projeto `build` continua produzindo o artefato do interpretador.
O [backend ELF64](AILIG_M4_SCALAR_ELF_0_1.md) e a
[imagem de laboratório](../ailig/spec/AILIG_M6_IMAGE_0_1.md) têm comandos próprios.
A entrada da imagem recebe dois u64 e devolve um u64. Objetos que recebem
endereços de células atômicas exigem outro chamador.

O [Flow 0.5](../ailig/spec/HOSTED_CAPABILITY_ABI_0_5.md) admite cinco efeitos.
A CLI do Flow concede apenas relógio e leitura. O host Rust incorporado oferece
admissão assinada, auditoria e recuperação com armazenamento privado.
O modo protegido limita TCP ao loopback.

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
