# 0041 · Composição de efeitos hosted

O [fluxo 0.4](../spec/AILIG_M7_HOSTED_FLOW_0_4.md) intercala kernels
AILIG tipados sob autoridades externas. A reserva persistida antes de cada
despacho evita a reutilização da mesma quota após falha. Uma interrupção
entre reserva e gravação do recibo pode consumir quota sem produzir efeito.
Mantemos a incerteza explícita e a aprovação nativa independente.
O contrato não promove a ABI hosted nem altera os perfis sem autoridade.
