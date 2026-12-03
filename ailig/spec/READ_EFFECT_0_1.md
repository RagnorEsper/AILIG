# AILIG Read Effect 0.1

Primeiro efeito real e somente leitura. Consulta exclusivamente o registro de namespaces
do `ContentStore` fornecido, exige consumo duravel de `namespace.read` e devolve a
identidade da geracao vinculada. Nao aceita caminho, nao le objeto arbitrario, nao usa
rede/processo/dispositivo e nao altera o store.

O comando Rust `namespace-read ROOT CONSUMPTION` usa diretamente o mesmo store e recibo
da API Python; as duas implementacoes devem produzir o mesmo documento canônico.

Falhas externas podem ser capturadas como `ailig.effect-outcome/0.1`: sucesso carrega o
recibo do efeito; erro carrega codigo estavel e `retryable`, nunca texto interno. A
primeira taxonomia distingue indisponibilidade, divergencia de autorizacao, namespace
ausente, contexto invalido, pedido invalido e store indisponivel. Ela ainda nao autoriza
repeticao automatica nem efeitos mutaveis.

O comando de teste Rust `namespace-read-outcome STORE AUTH CONTEXT CONSUMPTION` recebe
raizes somente da linha de comando do operador. O teste diferencial prepara o estado em
Python e exige igualdade byte a byte do JSON canonico Rust para sucesso e pedido invalido.
O mesmo teste provoca deterministicamente recibo ausente/divergente, namespace ausente,
contexto nao allowlisted e store indisponivel. Nenhum caso altera o ticket consumido.

A classificacao nao consulta texto de erro. Python usa `ReadEffectError(code,retryable)`;
Rust usa o enum `ReadEffectFailure`. As APIs textuais antigas existem apenas na borda de
compatibilidade e nao participam da decisao do outcome.
