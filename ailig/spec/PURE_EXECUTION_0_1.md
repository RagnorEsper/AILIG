# Semantica de execucao pura AILIG 0.1

## Escopo

O primeiro interpretador executa somente modulos `profile: pure` previamente aceitos
pelo validador AILIG 0.1. Nenhuma capacidade, efeito, syscall, arquivo, rede, processo,
relogio, aleatoriedade ou dispositivo fica disponivel.

Operacoes suportadas:

- `const.int`: produz um literal `i32` ou `i64` dentro da faixa do tipo;
- `const.bool`: produz um literal booleano;
- `arith.add`: soma dois inteiros do mesmo tipo, sem wrap;
- `arith.sub`: subtrai dois inteiros do mesmo tipo, sem wrap;
- `arith.mul`: multiplica dois inteiros do mesmo tipo, sem wrap;
- `cmp.eq`: compara a igualdade de dois inteiros do mesmo tipo e produz `bool`;
- `cmp.lt`: compara a ordem de dois inteiros do mesmo tipo e produz `bool`;
- `value.select`: escolhe entre dois valores do mesmo tipo usando uma condicao `bool`;
- `result.return`: encerra um entrypoint e devolve exatamente um valor.

## Avaliacao

1. O entrypoint e fornecido explicitamente ou inferido somente quando ha um unico.
2. O entrypoint deve ser `result.return`.
3. Dependencias `from` sao avaliadas por demanda, independentemente da ordem textual.
4. Cada operacao e avaliada no maximo uma vez por execucao.
5. Ciclos sao rejeitados pelo validador; nao existem loops implicitos.
6. Inputs literais sao permitidos quando aceitos pelo schema/tipo.
7. Overflow de `i32`/`i64` e erro deterministico; nunca ocorre wrap silencioso.
8. O resultado inclui hash canonico do modulo e trace topologico das operacoes.
9. `value.select` avalia as duas alternativas puras por demanda do proprio no; nao e
   branch lazy e nao introduz bloco, salto ou loop.

## Erros

Falhas de validacao, perfil, entrypoint, ciclo, tipo, literal ou overflow impedem a
execucao e nao produzem efeitos. Diagnosticos usam caminhos/IDs estaveis, mas o texto
ainda pode evoluir durante a serie 0.x.

## Limites

Este interpretador Python e referencia semantica de bootstrap, nao runtime de kernel.
Ele nao autoriza efeitos e nao executa os perfis `system`, `web`, `device`, `boot`,
`agent` ou `compute`. Um segundo interpretador e testes diferenciais serao exigidos
antes de ampliar o conjunto de operacoes.
