# AILIG

AILIG é uma linguagem de programação de sistemas e sua toolchain. Foi criada por
**Renato de Paula Moreira** para que pessoas e IAs possam escrever, analisar,
modificar e compilar kernels, drivers, bibliotecas, serviços e aplicativos.

O projeto entrega a linguagem, a toolchain e evidência de conformidade.
O desenvolvimento está nos marcos M0–M9. O [M4 aceito](docs/AILIG_M4_ACCEPTANCE.json)
entrega o backend ELF64 experimental para Linux x86-64. O M5 está em
desenvolvimento no [PR #3](https://github.com/RagnorEsper/AILIG/pull/3).
O [exemplo de fluxo atômico](ailig/examples/m5_atomic_flow.ailig) combina
compare-exchange, aritmética, desvio e junção em uma célula de pilha.
Os binários experimentais estão sujeitos à revisão dos runtimes
e avisos de redistribuição por alvo.

- [Guia da linguagem e da toolchain](ailig/README.md)
- [Charter](ailig/spec/CHARTER.md)
- [Roadmap da linguagem](AILIG_RESEARCH_AND_ROADMAP.md)
- [Estado atual](project_memory/CURRENT_STATE.md) e [retomada](project_memory/RECOVERY_PROMPT.md)
- [Licença](LICENSE), [autoria](AUTHORS.md), [atribuição de copyright](NOTICE) e
  [avisos de terceiros](ailig/THIRD_PARTY_NOTICES.md)

Para começar a contribuir, consulte [CONTRIBUTING.md](CONTRIBUTING.md).
