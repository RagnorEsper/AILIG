# Estado em 20/12/2026

## Desenvolvimento

O [plano pós-M9](ROADMAP.md) prioriza funcionalidades e conformidade. Os comparativos ficam para a fase final. O [reconhecedor incremental](../bootstrap/README.md) em AILIG aceita identificadores e inteiros decimais. A função `scan` separa lexemas em assinaturas e corpos de funções e informa erros por deslocamento em bytes. O analisador reconhece o cabeçalho canônico de versão e literais com escapes JSON. O [validador de literais](../bootstrap/value.ailig) verifica UTF-8, escapes, escalares char e Base64URL canônico com limites de capacidade. O [parser de declarações](../bootstrap/declaration.ailig) associa literais de let a char, bytes e string, incluindo a capacidade. O parser de let valida bool e os dez tipos inteiros de 8 a 128 bits. O [parser de assinaturas](../bootstrap/README.md) reconhece fn e export fn, parâmetros únicos em ordem e tipos de retorno simples. A [validação do bloco de entrada](../bootstrap/README.md) confere quantidade, ordem e tipos dos parâmetros e retornos diretos de parâmetros. O [bloco de entrada](../bootstrap/README.md) aceita declarações locais com literais e retorno de parâmetros ou valores locais. O [parser do bloco de entrada](../bootstrap/README.md) valida operações aritméticas inteiras entre parâmetros e valores locais. O parser aceita comparações de inteiros e operações booleanas encadeadas. O parser valida operações bit a bit e deslocamentos com distância u32. O parser valida conversões explícitas entre inteiros nos três modos do compilador. O parser valida chamadas diretas a funções declaradas, incluindo ordem, quantidade e tipos dos argumentos e tipo de retorno. O [módulo de fluxo](../bootstrap/flow.ailig) valida jump e branch isolados, incluindo destinos, argumentos e condições. O [teste integrado](../tools/bootstrap/test_graph.py) valida funções com múltiplos blocos. O [módulo de grafo](../bootstrap/graph.ailig) detecta ciclos e blocos inacessíveis com a pilha mantida em Python. O [validador experimental de módulos](../tools/bootstrap/test_module.py) verifica assinaturas, exportações, ordem dos nomes e ciclos de chamadas diretas no perfil pure. A [reconstrução parcial](../bootstrap/hosted-linux.json) reproduziu seis componentes em duas séries de três passagens. O teste estático isolado repetiu 12.009 transições. O M10 continua aberto. O [leitor estático](../tools/bootstrap/storage.c) usa C e AILIG para ler e indexar até 1 MiB por fonte nas passagens 2 e 3. Os seis arquivos passaram em isolamento sem Python ou Rust. O [controlador nativo de escopos](../tools/bootstrap/scopes.c) indexa símbolos, funções e destinos e mantém a pilha de travessia com transições em AILIG. A extensão local da PR #66 armazena assinaturas e monta as adjacências em C. Falta reproduzir a suíte isolada em Linux. O índice em C delimita funções e blocos para a validação e a geração de CIR. O índice já consome AILTOK01 diretamente. O controlador nativo gera os eventos dos blocos. O controlador C e flow.ailig validam jump e branch diretamente. O controlador C valida e registra assinaturas de funções e blocos com declaration.ailig. O controlador C e os reconhecedores AILIG validam os corpos das funções no percurso de módulos. A próxima etapa é migrar a coordenação da validação do módulo, incluindo a ordem das funções e as exportações.
O [piloto de desempenho](../docs/benchmarks/PHASES.md) concluiu a etapa 1A em Linux.
A [manutenção cumulativa](../docs/fused/README.md) cobre 100 alterações
de lógica e suas reversões. A migração seguinte verificou 11 mudanças de
interface, 20 combinações incompatíveis e 11 reversões em Python e Rust.
O [controle de esclarecimentos](../docs/clarify/README.md) validou 308 decisões determinísticas e 328 casos por executor. O [piloto Codex](../docs/clarify_live/README.md) registrou 30/30 decisões corretas e 429.580 tokens, com 120 eventos de erro intermediários. A próxima comparação exige novos itens pareados entre linguagens e identificação do modelo.

## Limites das evidências

- A [revisão M0–M9](../docs/AILIG_M0_M9_REVIEW.md) em `315ee5f` é a referência
  experimental. O [aceite M9](../docs/AILIG_M9_ACCEPTANCE.json) cobre apenas
  os pacotes de `a50f52f`. A distribuição pública continua bloqueada.
- A [matriz normativa](../ailig/evidence/normative_matrix_0_1.json) mantém
  abertas as lacunas `systems-effects` e `ai-graph-patch`.
- Os [experimentos de contexto](../docs/context2b/README.md) distinguem
  contagens locais e sessões reais. Ainda falta reprodução por terceiros,
  requisito final obrigatório. O M10 está em desenvolvimento e o M11 permanece planejado.

Consulte o [histórico](PHASE_HISTORY.md) para resultados por etapa e a
[retomada](RECOVERY_PROMPT.md) para verificar uma nova revisão.
