# 0036 — Proveniência de referências devolvidas em chamadas nativas

A [ADR 0037](0037-selected-borrows.md) substitui a restrição de origem única deste registro.
O backend Linux x86-64 amplia o [fluxo de pilha](0024-atomic-stack-flow.md)
para funções internas que devolvem uma referência única a u64 recebida por
empréstimo. A entrada pública continua recebendo dois u64 e devolvendo u64.

A análise visita as funções na ordem de dependências. Cada função que devolve
uma referência precisa apontar para o mesmo parâmetro em todas as saídas.
O compilador registra a posição formal e resolve sua origem em cada chamada.
Isso permite renomear e permutar parâmetros entre funções. Em uma junção,
a identidade física e a condição de empréstimo devem coincidir.

A função devolve o endereço em RAX. Como a origem é conhecida, o chamador
usa a posição original para acessos e para novos empréstimos. A referência
devolvida não adquire o direito de liberar a alocação. Liberar a célula pelo
proprietário invalida todas as suas vistas. Duas entradas de uma mesma chamada
ou aresta não podem designar a mesma célula, mesmo com nomes diferentes.

O [exemplo](../examples/m5_return_borrow.ailig) permuta duas referências,
devolve uma delas por duas saídas e realiza uma soma atômica através da vista.
Os testes comparam Python, Rust e objetos ELF, incluindo estouro modular,
reencaminhamento e rejeição de referências locais ou expiradas. A instalação
Linux verifica as duas saídas e a reprodutibilidade do objeto.

Continuam fora deste subconjunto a devolução de referências com origem
escolhida em execução, a transferência de posse e referências a agregados.
As regras dos interpretadores permanecem inalteradas.
