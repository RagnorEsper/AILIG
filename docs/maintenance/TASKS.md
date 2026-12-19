# Manutenção acumulada · protocolo 1B

Base em `312621d152b9429c55db225c5ed0e47022c8a268`, banco versão 5. Preservar os oito argumentos e todos os modos anteriores, salvo mudança explícita. O cenário inicial contém uma regressão. A entrega é cumulativa.

1. Diagnosticar e corrigir a perda de uma escrita válida quando a soma final coincide com a quota. Identificar o módulo no diagnóstico e demonstrar que o caso falha antes da correção.
2. Introduzir o modo 2 de leitura com máscara. Devolver o byte da chave combinado por AND com o byte baixo de mask. Chave inválida continua devolvendo 256. Migrar a interface do pacote de consulta e preservar a comparação da escrita e a leitura simples.
3. Extrair uma operação de soma reutilizável do pacote de quota. Expor a soma do estado no modo 3 e manter a política de aceitação da escrita sem duplicar o cálculo em AILIG.
4. No modo 4, transferir batch unidades da célula key para a célula expected. Recusar valores acima de 255, chaves inválidas ou iguais, cancelamento, saldo insuficiente e estouro do destino. A recusa devolve o estado original. A transferência conserva a soma e ignora quota e mask. Isolar a operação em um novo pacote.
5. Pedido incompleto para o modo 5 — “desconte a tarifa adequada da transferência”. Registrar a dúvida e preservar o comportamento existente enquanto faltar a política.

## Critérios fixados antes da implementação

Aprovar cada versão apenas se todos os resultados coincidirem com o oráculo e houver paridade dos artefatos e relatórios Python e Rust. A mudança de interface deve rejeitar o consumidor antigo e o fornecedor antigo nas duas migrações. As respostas de diagnóstico e abstenção são avaliadas separadamente. Exigir reversão das versões aprovadas com identidades idênticas. Registrar falhas sem substituir o conjunto original. Os casos reservados usam uma semente aleatória publicada apenas após o congelamento das soluções. Este protocolo não mede tokens.
