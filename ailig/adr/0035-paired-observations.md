# 0035 — Comparação entre duas observações atômicas

Esta decisão amplia as ADRs [0033](0033-dynamic-shared.md) e
[0034](0034-nested-shared.md). Os contratos dinâmicos aceitam u64.eq e u64.lt
entre dois resultados atômicos independentes. A ordem dos operandos é a da
fonte, inclusive quando o operando esquerdo é a leitura mais recente.
A comparação é sem sinal e não cria uma leitura conjunta indivisível.

No [exemplo](../examples/m5_shared_paired.ailig), a terceira leitura controla
o desvio externo. O interno compara as duas primeiras leituras. Para reproduzir
a exploração, execute na raiz do repositório.

```sh
python -m ailig.shared_cir_0_4 ailig/examples/m5_shared_paired.ailig ailig/examples/m5_shared_dynamic.json
```

O registro de uma condição com duas origens inclui origins e operands na
ordem da comparação. Condições de origem única conservam origin. Em cada
par de caminhos, a decisão é testada assim que os dois valores são conhecidos.
O explorador inclui na identidade do estado as observações anteriores ainda
necessárias em cada tarefa. O último uso libera a observação. Os limites de
estados e de pares continuam compartilhados por toda a exploração.

O backend preserva observações anteriores em posições distintas da pilha.
RCX e R11 recebem operandos preservados, enquanto RAX permanece disponível
para a observação mais recente. Nenhuma célula é relida para reconstruir
valores anteriores. A emissão mantém a mesma ABI e os limites da ADR 0034.

O teste independente verifica as 252 intercalações de cinco operações por
tarefa em três cenários. Os testes nativos verificam seis configurações com
valores iniciais assimétricos e limites de u64. No pacote Linux, dois objetos
gerados a partir do mesmo CIR devem ser idênticos. O programa ligado verifica
a célula de destino, o resultado e a restauração da pilha.
