# 0042 · Fonte de fluxos e biblioteca por perfil

A [fonte Flow 0.5](../spec/AILIG_M7_FLOW_SOURCE_0_5.md) compartilha o
executor, o diário e o replay com os fluxos 0.4. A validação do programa
intermediário repete as restrições da fonte para impedir que uma entrada
JSON conceda acesso a efeitos ou memória fora do perfil. A versão separada
preserva o contrato 0.4 e delimita o alcance do interpretador experimental.
