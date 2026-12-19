# 0043 · Recursos hosted de uso único

O [contrato de recursos](../spec/AILIG_M7_RESOURCES_0_5.md) mantém o
comando e o destino TCP no host. O programa recebe apenas o resultado
u64 ou a falha. Um único uso limita a repetição de operações incertas,
inclusive quando um loop alcança o mesmo efeito novamente. Permanecem
separados o orçamento persistente do diário e a posse de cada recurso.
