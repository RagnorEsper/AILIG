# AILIG

AILIG é uma linguagem de programação de sistemas e sua toolchain. Foi criada por
**Renato de Paula Moreira** para que pessoas e IAs possam escrever, analisar,
modificar e compilar kernels, drivers, bibliotecas, serviços e aplicativos.

Para retomar o trabalho, consulte o [estado atual](project_memory/CURRENT_STATE.md), o [roteiro de retomada](project_memory/RECOVERY_PROMPT.md) e as [prioridades](project_memory/ROADMAP.md).

Para integração com agentes, consulte o [AILIG-SDK](https://github.com/RagnorEsper/AILIG-SDK), mantido e testado separadamente.

## Marcos e evidências

O projeto entrega a linguagem, a toolchain e evidência de conformidade.
O desenvolvimento está nos marcos M0–M11. O [M4 aceito](docs/AILIG_M4_ACCEPTANCE.json)
entrega o backend ELF64 experimental para Linux x86-64. O [M5](docs/AILIG_M5_ACCEPTANCE.json) cobre sincronização, dispositivos e controle de plataforma no escopo experimental x86-64. Instruções privilegiadas têm evidência por simulação e inspeção.
O [M6](ailig/spec/AILIG_M6_IMAGE_0_1.md) tem [aceite experimental](docs/AILIG_M6_ACCEPTANCE.json) para a imagem freestanding x86-64.
O [M7](docs/AILIG_M7_ACCEPTANCE.json) cobre a [ABI de capacidades do Flow 0.5](ailig/spec/HOSTED_CAPABILITY_ABI_0_5.md). Os provedores permanecem experimentais.
O [M8](docs/AILIG_M8_ACCEPTANCE.json) tem aceite experimental para edição e auditoria de grafos puros em Linux x86-64. O [M9](docs/AILIG_M9_ACCEPTANCE.json) tem aceite técnico experimental para os pacotes Linux GNU e Windows MSVC x86-64 de `a50f52f`. A distribuição pública permanece bloqueada.
A [revisão M0–M9](docs/AILIG_M0_M9_REVIEW.md) fixou a referência técnica do [piloto comparativo](docs/benchmarks/README.md). O piloto cobre quatro programas em AILIG, Python, Rust e C, além de 100 alterações locais reversíveis. O [ensaio com 30 desafios inéditos](docs/novel/README.md) inclui respostas de primeira tentativa, testes de estresse e contagens locais de tokens.

O [exemplo de fluxo atômico](ailig/examples/m5_atomic_flow.ailig) combina
compare-exchange, aritmética, desvio e junção em uma célula de pilha.
O [modelo de compartilhamento](ailig/adr/0025-shared-sc-oracle.md) compara duas tarefas com a execução nativa.
O [M10 está em desenvolvimento](bootstrap/README.md) na linha principal `main`.
O leitor nativo já analisa tipos, fluxo de controle e empréstimos de módulos de memória em AILIG.
Três funções do host C continuam necessárias. Consulte o [histórico da integração](project_memory/INTEGRATION_2026-12-30.md) e o [PR #68](https://github.com/RagnorEsper/AILIG/pull/68). Os novos comparativos ficam para a fase final.
O [experimento de migração](docs/fused/README.md) testa a compatibilidade entre
versões e a reversão de mudanças em 11 módulos.

- [Guia da linguagem e da toolchain](ailig/README.md)
- [Charter](ailig/spec/CHARTER.md)
- [Roadmap de desenvolvimento pós-M9](project_memory/ROADMAP.md)
- [Marcos e critérios da linguagem](AILIG_RESEARCH_AND_ROADMAP.md)
- [Estado atual](project_memory/CURRENT_STATE.md) e [retomada](project_memory/RECOVERY_PROMPT.md)
- [Licença](LICENSE), [autoria](AUTHORS.md), [atribuição de copyright](NOTICE) e
  [avisos de terceiros](ailig/THIRD_PARTY_NOTICES.md)

Para começar a contribuir, consulte [CONTRIBUTING.md](CONTRIBUTING.md).

O [roadmap M0–M11](AILIG_RESEARCH_AND_ROADMAP.md) inclui a recompilação do compilador em AILIG e a autonomia das ferramentas após o M9.

A [reprodução independente por terceiros](project_memory/ROADMAP.md#6-reprodução-independente-por-terceiros)
é requisito obrigatório para concluir o projeto. Permanece pendente.
