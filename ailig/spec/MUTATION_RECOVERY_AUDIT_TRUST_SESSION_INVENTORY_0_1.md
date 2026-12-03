# AILIG Mutation Recovery Audit Trust Session Inventory 0.1

O inventario valida integralmente o journal antes de filtrar. `policy_sha256=null` lista
todas as politicas observadas; um hash explicito seleciona somente recibos dessa politica.
Entradas sao unicas e ordenadas por `receipt_sha256`, e `count` deve coincidir exatamente.

`inventory_sha256` cobre filtro, entradas, contagem e `read_only=true`. Resultado vazio e
valido e explicito. O inventario nao conta aberturas repetidas, nao infere ordem/tempo e
nao transforma observacao de politica em confianca ou autorizacao.
