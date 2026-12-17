# M9 — Independência operacional do pacote

Após verificar o SHA-256 do ZIP por uma fonte confiável e instalar o pacote,
execute fora do checkout, usando o caminho absoluto da instalação como PREFIX.

```sh
python -I PREFIX/bundle.py independence PREFIX
```

O comando também integra o teste `smoke`. O relatório `ailig.independence/0.1`
registra hashes das ferramentas e resultados. Compare relatórios da mesma
instalação. O hash do relatório permite detectar diferenças, sem autenticar a origem.

| Etapa | Dependências | Evidência |
| --- | --- | --- |
| Construção do pacote | checkout, Rust/Cargo, linker do alvo e Python | ZIP e manifesto |
| Instalação e verificação | Python e biblioteca padrão | conferência de hashes |
| Criação, diagnóstico, correção e build | ailig e ailig-graph, bibliotecas do sistema | erro de nome, selo vencido, teste com 43, correção e dois builds idênticos |
| Execução sem fontes | ailig e artefato JSON | retorno 42 e rejeição de hash adulterado |

O processo Python coordena a prova. Os subprocessos recebem somente os dois
binários no PATH e um diretório temporário. Isso não impede acesso por caminho
absoluto ou à rede. O JSON exige o runtime AILIG. O teste de ELF é separado.

Linux x86_64 GNU passou localmente com binários de depuração. Windows x86_64
GNU e MSVC requerem confirmação por alvo. Para fechar M9, registrar testes
em ambientes limpos sem checkout ou Rust, bibliotecas e versões mínimas
por alvo e proveniência dos pacotes de distribuição.

## Auditoria do ZIP

A etapa de empacotamento do PR #9 passou em Linux GNU e Windows MSVC
na revisão edf0ea24. A nova etapa audit usa outro executor por alvo, sem
checkout, com PATH vazio para a auditoria. Confere o ZIP e o arquivo de
checksum contra o hash fornecido pelo job de construção antes de carregar
bundle.py. O relatório audit.json contém a revisão, hashes, ambiente e duas
execuções idênticas da prova. A CI pode ter Rust pré-instalado no disco.

Para repetir com uma cópia confiável da ferramenta e valores conhecidos
da construção, execute o comando abaixo.

```sh
python -I bundle.py audit PACKAGE.zip --sha256 SHA256 --target TARGET --revision COMMIT
```

A correspondência com o job de origem não equivale a uma assinatura de release.
