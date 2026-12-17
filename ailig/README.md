# AILIG

Criada por **Renato de Paula Moreira**, autor original da linguagem e do
projeto AILIG. Consulte [Autoria](AUTHORS.md) e [Copyright](NOTICE).

> **Estado em 2026-12-16.** O repositório ativo é `RagnorEsper/AILIG`.
> O [M4 foi aceito](../docs/AILIG_M4_ACCEPTANCE.json) para Linux x86-64
> e integrado à `main`. O [PR #3](https://github.com/RagnorEsper/AILIG/pull/3)
> integrou a primeira etapa do M5 com o [subconjunto atômico u64](spec/AILIG_M5_ATOMIC_U64_0_1.md).
> A [matriz normativa](evidence/normative_matrix_0_1.json) mantém dois gaps
> e `promotion_state=blocked`. O [handoff](../project_memory/ACTIVE_HANDOFF_2026_12_01.md)
> registra o ponto de retomada.

AILIG e a plataforma linguistica nativa planejada para o CDBOS. Este diretorio
contem o bootstrap executavel da especificacao e das ferramentas. Ele ja possui
compiladores do subconjunto humano, validadores e interpretadores independentes em
Python e Rust; ainda nao e uma linguagem 1.0 nem contem codigo de kernel.

## Verificar um arquivo

Na raiz do repositório, com Rust 1.99.0 instalado, execute

```sh
cargo build --locked --manifest-path ailig/validator-rs/Cargo.toml --bin ailig
ailig/validator-rs/target/debug/ailig check ailig/examples/m5_atomic_flow.ailig
```

No pacote instalado, use `bin/ailig check examples/m5_atomic_flow.ailig`.
O comando identifica a versão e a família da fonte antes de validar. Ele
cobre módulos 0.1, funções 0.2, corpos limitados e estruturados 0.3,
perfis 0.4, épocas 0.3/0.4, memória 0.4 e atomics especializados 0.1.
O modo de arquivo verifica declarações e tipos sem executar o programa.
Uma fonte válida pode exigir operações fora do subconjunto nativo.
Projetos com manifesto preservam o fluxo próprio, inclusive `--store`.

O exemplo usa um compare-exchange forte. Se `a` for 41, grava `b` e
devolve `b + b`. Caso contrário, mantém `a` e devolve `a - b`. As duas
contas são módulo 2⁶⁴. Consulte o [contrato do M5](spec/AILIG_M5_ATOMIC_U64_0_1.md)
para os limites da execução.

## Objetivo da linguagem

A entrega final e uma linguagem de sistemas completa para IAs escreverem kernels,
drivers, bibliotecas, servicos e aplicativos do CDBOS, com ferramentas e comportamento
auditavel. Nao e apenas uma linguagem de orquestracao. Entregar esses kernels,
drivers e aplicativos nao faz parte da entrega da linguagem; exemplos minimos servem
como evidencias de capacidade. O bootstrap atual ainda nao cumpre todo esse objetivo.
Leia [o objetivo e o escopo no Charter](spec/CHARTER.md#objetivo-final-e-escopo-da-entrega--2026-10-30)
antes de planejar ou implementar extensoes.

O [roadmap ativo](../AILIG_RESEARCH_AND_ROADMAP.md) define os marcos de
linguagem, memória, ABI, código de máquina e freestanding. O fluxo de
projeto interpretado ainda produz artefatos CIR. A emissão ELF64 é
exposta pelo [emissor experimental](../docs/AILIG_M4_SCALAR_ELF_0_1.md)
e validada com o pacote Linux instalado.

Consulte a [referencia consolidada](../docs/AILIG_LANGUAGE_REFERENCE.md) para
suporte por recurso, camada e perfil. O inventario verificavel cobre declaracoes
de tipos/operacoes e evidencia de implementacao; nao concede promocao semantica.
Decisao do primeiro alvo: [ADR 0008](adr/0008-initial-systems-target-and-backend-order.md).

```text
python -m ailig.normative_matrix_0_1 --check
python -m ailig.language_inventory_0_1 --check
```

## Estado do bootstrap

- `AILIG-G` textual compila para CIR canônica com source map e round-trip; a
  extensão 0.2 inicial aceita função exportada tipada e argumentos de runtime.
- CIR 0.1 executável e CIR tipada 0.2 com interfaces, corpos, ligação e chamadas puras.
- CIR estruturada 0.3 com blocos, `branch`, `jump`, chamadas ligadas e limites exatos.
- Contrato de memória 0.3 com alvo, regiões, empréstimos, layouts, fronteiras unsafe,
  programa temporal, prova tipada de alinhamento/limites e vínculo linear à CIR
  estruturada, execução física de `bool`/`i32`/`i64`, arrays fixos e records semantic aninhados, allocator com backing temporal real, capabilities compartilháveis com orçamento vivo e reutilização após revogação, reads/writes SSA path-sensitive de retornos, operações após joins e valores cross-function com ocorrência explícita
  ou saída pura interna com `memory.write`, além de `memory.read` injetado em
  parâmetro ou diretamente em porta SSA tipada, em Python/Rust.
- Valores semanticos gerais `array` e `record` independentes de layout, com
  construcao/projecao tipada na CIR, sintaxe AILIG-G lossless, limites estaticos,
  receipts e conformance diferencial Python/Rust.
- Schemas fail-closed e registro 0.3 sincronizado com os validadores Python/Rust.
- Corpus positivo, negativo, diferencial, property-based e harness libFuzzer.
- Protocolos transacionais, capacidades, evidências e recuperação do orquestrador.
- CI Windows/Linux para testes, schema/registry drift, fmt, clippy e fuzz build.

## Comandos

Escrita experimental de arquivos novos está disponível pela interface de operador
`ailig hosted-create check/run/replay` e pelo adaptador Python com aprovação da
intenção exata. Ela não sobrescreve destinos existentes e não concede à IA o poder
de emitir aprovações. Contrato e limites em
[HOSTED_FILE_CREATE_ABI_0_4.md](spec/HOSTED_FILE_CREATE_ABI_0_4.md).
O serviço persistente `serve-approved` permite executar somente uma intenção já
aprovada. O handle do guest não recebe caminhos/argumentos nem emite aprovação;
o registro dessa ferramenta na aplicação continua separado do protocolo nativo.

Depois de `cargo install --path ailig/validator-rs`, a interface pública inicial é:

```powershell
ailig new minha-calculadora
ailig check minha-calculadora
ailig run minha-calculadora "[]"
ailig test minha-calculadora
ailig fmt minha-calculadora
ailig fmt --check minha-calculadora
ailig build minha-calculadora
ailig lock meu-aplicativo C:\ailig-store
ailig build meu-aplicativo --store C:\ailig-store
ailig check meu-aplicativo --store C:\ailig-store
ailig run meu-aplicativo "[]" --store C:\ailig-store
ailig test meu-aplicativo --store C:\ailig-store
ailig exec minha-calculadora\build\ailig-build.json "[]"
ailig clean minha-calculadora
ailig install minha-calculadora C:\ailig-store
ailig installed C:\ailig-store
ailig exec-installed C:\ailig-store minha-calculadora BUILD_SHA256 "[]"
ailig pin C:\ailig-store minha-calculadora stable BUILD_SHA256
ailig exec-alias C:\ailig-store minha-calculadora stable "[]"
ailig aliases C:\ailig-store minha-calculadora
ailig unpin C:\ailig-store minha-calculadora stable
ailig uninstall C:\ailig-store minha-calculadora BUILD_SHA256
ailig check ailig\examples\calculator_add.ailig
ailig run ailig\examples\calculator_add.ailig "[20,22]"
```

`run` usa por enquanto o entrypoint convencional `main`. Os comandos longos abaixo
permanecem disponíveis para conformidade, diagnóstico e compatibilidade do bootstrap.
`new` cria um manifesto 0.2 e `src/main.ailig` + `src/answer.ailig`, demonstrando um
import real sem sobrescrever diretório existente;
`check` e `run` aceitam tanto arquivo-fonte quanto diretório de projeto.
`new` também cria `tests/returns_42.json`; `test` executa os casos ordenados e emite
um relatório 0.2 ligado por hash ao projeto, build, casos e outcomes.
`fmt` formata todas as fontes do manifesto em uma transação com rollback; `fmt --check`
detecta drift no conjunto sem escrever e é apropriado para CI.
`build` grava `build/ailig-build.json`, artefato autocontido e reproduzível com
manifesto, fonte, interface, corpos, source map e identidade canônica.
`exec` valida o build e executa os corpos CIR incorporados; ele funciona sem o
diretório-fonte original. `execute-project-build-0.1` emite o outcome normativo completo.
`clean` remove somente `build/ailig-build.json`, preserva outras saídas e é idempotente.
`install` guarda builds validados por nome e hash; `installed` os lista deterministicamente
e `exec-installed` exige a identidade completa, mantendo versões lado a lado.
`pin` e `exec-alias` oferecem nomes legíveis sem seleção implícita; `uninstall` recusa
builds referenciados e nunca remove saídas desconhecidas.

Módulos podem importar funções públicas explicitamente com
`import library.math::add as add`. O compilador multifonte resolve visibilidade, rejeita
ciclos e gera símbolos internos sem colisão, com paridade integral Python/Rust.

Projetos `ailig.project/0.2` declaram versão SemVer, fontes ordenadas e `entry_module`.
Os comandos públicos `new`, `check`, `run`, `test`, `fmt`, `build`, `exec` e o store reconhecem builds
multifonte autocontidos sem alterar o formato 0.1.

Projetos `ailig.project/0.3` podem declarar dependências com requisitos exatos ou
compatíveis. `ailig lock PROJECT STORE` resolve apenas builds locais validados e grava
`ailig-lock.json` com versões e hashes integrais, recusando versões ambíguas.
`ailig build PROJECT --store STORE` recompila fontes locais e dependências travadas,
produzindo um build autocontido que `ailig exec` executa sem o store original.
Grafos somente com dependências diretas usam o formato 0.3; quando um pacote possui
dependências próprias, o formato 0.4 incorpora e inventaria todo o grafo transitivo.
`check`, `run` e `test` aceitam a mesma opção explícita e nunca resolvem versões fora
do lock. `fmt` continua operando somente nas fontes locais e não requer store.

```powershell
python -m ailig.validator module ailig\corpus\positive\pure_add.module.json
python -m ailig.g_parser ailig\examples\pure_choice.ailig
python -m ailig.g_function_parser_0_2 ailig\examples\calculator_add.ailig
python -m ailig.g_function_parser_0_2 ailig\examples\calculator_module.ailig
python -m ailig.g_formatter ailig\corpus\positive\pure_add.module.json
python -m ailig.g_fuzz --seed 0xA11CDB05 --cases 200
python -m ailig.g_invalid_fuzz --seed 0xBADA11C --cases 1000
python -m ailig.registry check
python -m ailig.operation_registry_0_3
python -m unittest ailig.tests.test_memory_program_0_3 -v
python -m unittest ailig.tests.test_memory_access_plan_0_3 -v
python -m unittest ailig.tests.test_structured_memory_binding_0_3 -v
python -m unittest ailig.tests.test_memory_value_program_0_3 -v
python -m unittest ailig.tests.test_structured_memory_execution_0_3 -v
python -m ailig.validator corpus ailig\corpus
python -m ailig.interpreter ailig\corpus\positive\pure_add.module.json
python -m ailig.execution_differential
python -m ailig.pure_fuzz --seed 0xA11CDB05 --cases 1000
python -m ailig.benchmark --iterations 100 --warmup 10
python -m ailig.differential
python -m unittest discover -s ailig\tests -v
cargo test --manifest-path ailig\validator-rs\Cargo.toml
cargo check --manifest-path ailig\validator-rs\fuzz\Cargo.toml
cargo run --quiet --manifest-path ailig\validator-rs\Cargo.toml -- execute-memory-program-0.3 caminho\programa.json
cargo run --quiet --manifest-path ailig\validator-rs\Cargo.toml -- corpus ailig\corpus
cargo run --quiet --manifest-path ailig\validator-rs\Cargo.toml -- execute ailig\corpus\positive\pure_add.module.json
cargo run --quiet --manifest-path ailig\validator-rs\Cargo.toml -- compile-g ailig\examples\pure_choice.ailig
cargo run --quiet --manifest-path ailig\validator-rs\Cargo.toml -- check-g-functions-0.2 ailig\examples\calculator_add.ailig
cargo run --quiet --manifest-path ailig\validator-rs\Cargo.toml -- run-g-function-values-0.2 ailig\examples\calculator_add.ailig main "[20,22]"
cargo run --quiet --manifest-path ailig\validator-rs\Cargo.toml -- eval-g-function-values-0.2 ailig\examples\calculator_add.ailig main "[20,22]"
```

O último comando é o primeiro fluxo completo de programa AILIG-G: compila a
calculadora, deriva os tipos dos dois valores, liga, executa e devolve uma transação
verificável cujo resultado é `42`. O último argumento aceita JSON inline ou o caminho
para um arquivo JSON, o que permite uso interativo e automação reproduzível.
`eval-g-function-values-0.2` mostra a projeção concisa (`status`, `value` e tipo),
mas inclui os hashes do resultado e da transação para ligação à evidência completa.
`check-g-functions-0.2` valida fonte, tipos, chamadas e source map sem executar e
retorna módulo, exports e identidades canônicas; fonte inválida gera diagnóstico JSON.

O crate Rust possui dois alvos: a biblioteca `ailig_validator`, cuja primeira API
publica e `compile_g(source, source_name)`, e o binario CLI `ailig-validator`. Assim,
runtime, ferramentas e testes futuros podem consumir o parser sem iniciar subprocesso.
A API incorporavel `ailig.rust-api/0.1` tambem expoe validacao com recibo/hash canonico
e execucao pura tipada; o contrato esta em `spec/AILIG_RUST_API_0_1.md`.

No WSL/Linux, o smoke test coverage-guided com libFuzzer e AddressSanitizer e:

```bash
cd /mnt/e/CDBOS/ailig/validator-rs
bash fuzz/run_smoke.sh 60
```

O validador Python e uma ferramenta de bootstrap, nao a trusted computing base
definitiva. O validador Rust e a segunda implementacao inicial e deve permanecer em
conformidade diferencial com o mesmo corpus. Ambos ainda sao bootstrap e nao estao
autorizados a validar runtime privilegiado ou codigo de kernel.

## Documentos

- [Charter](spec/CHARTER.md)
- [AILIG 0.1](spec/AILIG_0_1.md)
- [AILIG-G minima 0.1](spec/AILIG_G_0_1.md)
- [Diagnosticos 0.1](spec/DIAGNOSTICS_0_1.md)
- [Registro consolidado de operacoes 0.3](spec/OPERATION_REGISTRY_0_3.json)
- [Arquitetura de perfis 0.2](spec/AILIG_PROFILE_ARCHITECTURE_0_2.md)
- [Controle de fluxo estruturado 0.3](spec/STRUCTURED_CONTROL_FLOW_0_3.md)
- [Modelo de memoria 0.3](spec/MEMORY_MODEL_0_3.md)
- [Proveniencia e licencas](spec/PROVENANCE_POLICY.md)
- [Modelo de ameacas](spec/THREAT_MODEL.md)
- [Benchmark baseline](spec/BENCHMARK_BASELINE.md)
- [Teste diferencial](spec/DIFFERENTIAL_TESTING.md)
- [Execucao pura 0.1](spec/PURE_EXECUTION_0_1.md)
- [Boa formacao de dataflow 0.1](spec/WELL_FORMED_DATAFLOW_0_1.md)
- [Conformidade diferencial de execucao](spec/EXECUTION_DIFFERENTIAL.md)
- [Fuzzing de propriedades pure](spec/PURE_FUZZING.md)
- [Coverage-guided fuzzing](spec/COVERAGE_GUIDED_FUZZING.md)
- [ADR-0001](adr/0001-canonical-multilevel-ir.md)
- [ADR-0002](adr/0002-deterministic-authority.md)
- [ADR-0003](adr/0003-bootstrap-json-python.md)
- [ADR-0006: nomes e linhagem da CIR](adr/0006-stable-representation-names-and-cir-lineage.md)
- [Manifesto de projeto 0.1](spec/PROJECT_MANIFEST_0_1.md)
- [Testes de projeto 0.1](spec/PROJECT_TESTING_0_1.md)
- [Formatação funcional 0.2](spec/FUNCTION_FORMATTING_0_2.md)
- [Build de projeto 0.1](spec/PROJECT_BUILD_0_1.md)
- [Roadmap geral](../AILIG_RESEARCH_AND_ROADMAP.md)

## Licença e contribuições

Os materiais próprios da AILIG são distribuídos sob [Apache-2.0](LICENSE).
Veja os [avisos de terceiros](THIRD_PARTY_NOTICES.md) e as
[diretrizes de contribuição](CONTRIBUTING.md). Quem escreve um programa
em AILIG escolhe a licença do seu próprio código. Ao incorporar bibliotecas,
runtime, templates ou outro código distribuído, preserve os termos aplicáveis
à parte incorporada.
