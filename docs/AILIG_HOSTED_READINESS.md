# AILIG hosted readiness

Este documento publica o contrato de prontidao do hosted vertical slice apos os marcos M1-M7. O estado `ready` nao significa que toda a plataforma AILIG esta concluida; significa que este vertical slice satisfaz o conjunto verificavel de invariantes abaixo e possui evidencia reproduzivel de release.

Schema canonico do relatorio: `ailig.hosted-readiness/0.1`.

## Invariantes consolidados

O relatorio de readiness so pode ser emitido quando todos estes identificadores normativos permanecem presentes e verificaveis:

- `registry-content-addressed`
- `schema-validation-fail-closed`
- `registry-provenance-bound-to-receipts`
- `replay-and-recovery-registry-consistent`
- `operational-diagnostics-bounded-and-hashed`
- `ubuntu-windows-python-3.11-3.14-compatible`
- `release-evidence-complete-and-hashed`
- `canonical-validation-documentation-synchronized`

## Gate de readiness

O job final baixa as oito evidencias de compatibilidade geradas por Ubuntu 24.04 e Windows Server 2025 nas linhas Python 3.11, 3.12, 3.13 e 3.14. O agregador de release rejeita matriz incompleta, combinacoes duplicadas, campos extras, hash adulterado, versao fora da linha e divergencia de registry.

Depois dessa agregacao, `readiness.py` compara o `registry_sha256` das evidencias com o registry publicado no checkout do commit que esta sendo validado. Se houver divergencia, o estado `ready` nao pode ser produzido.

O relatorio final contem apenas schema, resultado, identidade do registry, contagem da matriz, runners, linhas Python, invariantes e `readiness_sha256`. Paths locais, conteudo de schemas, stdout de programas, tokens e detalhes privados do runner nao fazem parte do envelope.

## Interpretacao do estado

`ready` significa que o hosted vertical slice possui registry verificavel, validacao fail-closed, proveniencia consistente, replay/recovery coerentes, diagnosticos operacionais limitados, compatibilidade cruzada comprovada, evidencia de release hashada e documentacao sincronizada.

Esse estado deve ser revalidado para cada alteracao relevante. Qualquer falha no registry, nas oito evidencias, na documentacao ou no hash do relatorio torna o gate vermelho. Fallback de patch Python continua permitido somente dentro da mesma linha, conforme `AILIG_HOSTED_RELEASE.md`.

## Proximos incrementos apos consolidacao

O hosted vertical slice deixa de ser o foco principal de hardening. Os proximos incrementos da AILIG devem retornar ao roadmap principal da linguagem: consolidacao CIR 0.3/0.4, perfis `pure/hosted/systems/freestanding`, memoria temporal, forma humana AILIG-G e Graph/Patch para IA, toolchain/backends e Developer Preview. O readiness deste slice deve permanecer como regressao obrigatoria enquanto esses componentes evoluem.
