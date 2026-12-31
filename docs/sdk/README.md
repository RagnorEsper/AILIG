# AILIG AI SDK experimental

## Escopo e inventário (SDK-0)

| Interface existente | Uso no SDK | Limite |
|---|---|---|
| `compile_g`, `validate_artifact` em `ailig/validator-rs/src/api.rs` | Compilar e validar módulo CIR 0.1 | AILIG-G mínimo, perfil pure |
| `ailig.g_parser.compile_g`, `ailig.validator.validate_module` | Referência independente nos testes de paridade | Não substitui o backend Rust |
| `execute_pure` | Worker de execução pura SDK-3 | Sem efeitos externos; commit e rollback seguem fora do SDK |
| `ai_sdk_0_1::handle` e `ailig-ai-sdk` | Contrato JSON local, uma requisição por processo | 64 KiB, operações fechadas |
| `ailig_ai_sdk.Client` | Cliente Python local | Executável escolhido pelo operador |
| `ailig-ai-mcp` | MCP stdio experimental | Execução somente com autorização do operador |

## Decisão de integração

O adaptador Rust é a fronteira semântica. O cliente Python e o servidor MCP
reutilizam seu resultado. O hash inclui a proveniência fixa `sdk-input`.
O contrato `ailig.ai-sdk/0.1` aceita `capabilities` e `check` com `schema`
e `source` no segundo caso. Erros de compilação incluem `details` no formato
de diagnóstico do núcleo. Respostas válidas carregam o hash canônico.
O protocolo MCP usa o SDK Python MCP 1.26.0 e o transporte stdio com
negociação de versão. Não há serviço HTTP.

## Modelo de ameaças

O cliente e o texto de origem são não confiáveis. O operador escolhe o
executável por `AILIG_SDK_BIN` e deve confiar nesse binário e no ambiente.
O adaptador rejeita campos desconhecidos, operações não suportadas e entradas
acima do limite. O texto é compilado sem execução. O cliente Python limita
o tempo do subprocesso a dez segundos e não usa shell. Não há ferramentas
para rede, arquivos ou mutação expostas ao agente. O processo ainda herda as
permissões do usuário. No SDK-3, o supervisor aplica limites de processo
no Windows por Job Objects e no Linux por `setrlimit`. O worker recebe apenas
fonte AILIG-G mínima e executa o perfil puro validado. O supervisor encerra
o processo ao cancelar ou exceder o tempo. Há no máximo duas execuções por
instância. Diagnósticos são dados não confiáveis.

O isolamento limita recursos e separa processos. O worker e seu executável
devem ser confiáveis. O SDK não oferece sandbox para binários arbitrários,
restrição de rede no sistema operacional ou isolamento entre usuários.
Outras plataformas falham de forma fechada. O limite de CPU do Windows usa
tempo de usuário do processo e pode ser aplicado pelo sistema com atraso.

## Construção e uso

Na raiz, com Rust 2024 e Python 3.11 ou superior

```sh
cargo build --locked --manifest-path ailig/validator-rs/Cargo.toml --bin ailig-ai-sdk
cargo build --locked --manifest-path ailig/validator-rs/Cargo.toml --bin ailig-ai-runner --example sdk_supervisor_fixture
cargo build --locked --manifest-path ailig/validator-rs/Cargo.toml --bin ailig-ai-graph
python -m pip install -e './sdk/python[mcp]'
cargo test --locked --manifest-path ailig/validator-rs/Cargo.toml --lib ai_sdk_0_1
python -m unittest discover -s tests/integration -p 'test_ai_*.py'
```

Defina `AILIG_SDK_BIN` para o caminho absoluto do binário construído se ele
estiver fora de `ailig/validator-rs/target/debug`. Para um cliente MCP local,
configure o comando `python -m ailig_ai_sdk.mcp_server` e a variável
`AILIG_SDK_BIN` no ambiente do servidor. Use o Python do ambiente onde o
pacote foi instalado. A saída padrão é reservada ao protocolo.

## Execução pura SDK-3

O operador pode usar `Executor(caminho_do_runner, authorized=True).execute(fonte)`
com `Budget` opcional. O padrão é 3 s de parede, 2 s de CPU, 256 MiB,
256 operações e 64 KiB de saída. Um `threading.Event` passado em `cancel`
solicita cancelamento. Os limites aceitos estão em `execution.py`.

Para expor `ailig_execute` no MCP, defina `AILIG_ENABLE_EXECUTION=1` e
`AILIG_RUNNER_BIN` com o caminho absoluto do worker confiável. A ferramenta
usa os limites padrão. Sem essa configuração, a ferramenta não é anunciada.
O worker executado diretamente não aplica limites de sistema. Use o supervisor
para obter as garantias de recursos descritas acima.

## Workspace transacional SDK-4

O workspace SQLite armazena a fonte AILIG-G estruturada 0.3 e o histórico.
O worker Rust reutiliza a projeção e os patches tipados existentes. O escopo
experimental aceita módulos puros, até 256 nós e até 64 substituições de
declarações de operações por patch. A validação verifica estrutura, tipos,
escopo e identidade da base. Equivalência comportamental exige testes próprios.
O banco contém a fonte em texto e deve ficar sob controle do operador.

O operador usa `Workspace(caminho_db, caminho_worker).inspect_source(fonte)`
para obter IDs. Em seguida cria o banco com
`Workspace.create(caminho_db, caminho_worker, fonte, ids_autorizados, authorized=True)`.
O caminho do banco deve ser novo. `inspect()`, `propose(base, replacements)` e
`validate(patch)` não alteram o banco. `replacements` associa IDs de nós a
declarações completas de uma linha.

Um host confiável pode criar `Operator(workspace, authorized=True)` após a
aprovação do operador. `commit(patch, expected_head=numero)` revalida o patch
e publica atomicamente sob bloqueio SQLite. `rollback(expected_head=numero)`
reproduz o recibo do último commit e restaura a revisão anterior em uma nova
revisão. O número de revisão cresce inclusive após rollback, evitando a
reutilização de cabeças antigas. Conflitos levantam `ConflictError`.

Para habilitar consultas e propostas MCP, configure `AILIG_WORKSPACE_DB` e
`AILIG_GRAPH_BIN` com caminhos absolutos confiáveis. MCP não expõe commit ou
rollback. O modelo não escolhe caminhos nem amplia o escopo gravado no banco.
O host deve manter a autorização de escrita fora do agente. A API Python não
constitui uma fronteira de segurança contra código local com acesso ao banco.

Os testes incluem paridade Python/Rust, entradas inválidas, limite em bytes,
falha do backend e um cliente MCP em conexão stdio real. A reprodução por
terceiros e os gates de distribuição continuam pendentes.
