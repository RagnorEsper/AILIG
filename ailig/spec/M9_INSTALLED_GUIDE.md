# AILIG 0.1.0-local — guia do pacote experimental

Use um ZIP de origem confiável e confira o hash externo antes de executar
qualquer arquivo. Consulte INSTALL.txt para instalação e verificação.
Use um diretório de trabalho vazio fora da instalação. Adicione o diretório
bin do pacote ao PATH da sessão ou use o caminho absoluto de ailig.

## Primeiro projeto estruturado

Execute os comandos em ordem no mesmo diretório.

```sh
ailig structured new demo
ailig structured check demo
ailig structured test demo
ailig structured build demo
ailig exec demo/build/ailig-runtime.json "[]"
```

Confira o valor 42 no JSON. Em demo/src/main.ailig troque o literal 42 por
43. O check deve rejeitar o selo antigo. Execute os comandos abaixo.

```sh
ailig structured fmt demo
ailig structured seal demo
ailig structured test demo
```

O teste deve falhar com código 1. Restaure 42, repita os três comandos e
refaça build e exec. O selo registra o conteúdo, o teste verifica o resultado.
Para repetir o diagnóstico e a correção automaticamente, use o comando
independence de INSTALL.txt.

## Contratos e atualização

A CLI estruturada e seus artefatos são experimentais. O comando new sem
structured cria um projeto bootstrap de formato distinto. Preserve os fontes,
testes e o pacote anterior. Instale cada versão em prefixo separado, confira
os esquemas em schemas e consulte spec/AILIG_RUST_API_0_1.md para a API Rust.
Recompile os fontes com a versão nova e compare resultados antes de trocar
o PATH. Se o formato mudar, migre uma cópia e mantenha os originais para
reversão. Não há garantia de leitura de artefatos antigos nem prazo de
depreciação definido para esta série experimental.

## Ambientes

A CI constrói com Rust/Cargo 1.99.0, linker do alvo e Python 3.12. A instalação
e a auditoria usam Python. O fluxo estruturado usa os executáveis nativos e
as bibliotecas do sistema. O teste native-smoke requer Linux x86_64, cc e
GNU binutils. Para investigar dependências diretas, consulte o relatório
ailig-distribution da mesma revisão. Não extrapole o suporte de Windows
MSVC para Windows GNU.
