# 0044 · Verificação independente de Flow

O [contrato](../spec/AILIG_M7_VERIFIED_FLOW_0_5.md) usa implementações
independentes da compilação e do replay e um único despacho de efeitos.
Uma divergência prévia impede a execução. Uma divergência posterior
mantém o diário e não causa reenvio. O operador continua responsável por
selecionar provedores, proteger o armazenamento e validar o binário.
