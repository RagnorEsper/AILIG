# 0039 · Intrínsecos fechados de plataforma

Adotamos um [dialeto de destino](../spec/AILIG_M5_PLATFORM_0_1.md) com
assinaturas fixas, concessão externa por recurso e emissão de funções ELF.
A separação entre a seleção das funções e os estímulos do simulador permite
inspecionar instruções privilegiadas sem executá-las no host.
O modelo de dois contextos complementa a MMU de uma tarefa. A integração
de startup e ligação do ambiente freestanding permanece no M6.
