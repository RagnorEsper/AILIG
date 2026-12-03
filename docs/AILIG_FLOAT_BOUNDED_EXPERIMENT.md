## Integração com memória modelada — 2026-10-28

Leitura e escrita de bytes canônicos f32/f64 agora estão implementadas nos
executores de memória, inclusive no vínculo SSA estruturado. Consulte
ailig/spec/MEMORY_PRIMITIVE_CODECS_0_4.md. Não há acesso arbitrário à memória do SO.
As notas históricas abaixo sobre essa pendência foram superadas por esta etapa.

## Atualização — 2026-10-28

Além dos bits explícitos, use `f32dec"0.1"` ou `f64dec"0.1"` para literais
com arredondamento exato. Há predicados `is-*`, conversões `from-i32`, `to-f64`,
`to-u64-checked` e equivalentes para todos os inteiros de 8 a 128 bits.
Leia `ailig/spec/FLOATING_POINT_CONVERSIONS_0_4.md` para assinaturas, limites e
falhas; a seção histórica abaixo descreve a primeira integração.
Validação atual: 68 testes relacionados Python aprovados; os novos testes
comparam transações completas com Rust. O subconjunto continua experimental.

# Ponto flutuante no frontend bounded

Estado em 2026-10-28: extensão experimental executável, sem promoção da
Developer Preview. O gap geral `floating-point` permanece aberto.

O caminho existente AILIG-G bounded → CIR linear tipada → execução/recibo
aceita agora `f32` e `f64`. A seleção de modo pertence ao opcode completo
`float.soft.f32.<op>` ou `float.soft.f64.<op>`, participando do hash do programa.
Não há mudança silenciosa do ambiente numérico do host.

## Exemplo executável

`ailig/examples/soft_float_bounded.ailig` calcula `(1.5 + 2) * 2`:

```text
ailig 0.3
module numeric_demo
profile pure
export fn main() -> f32
  let a:f32 = f32bits"3fc00000"
  let b:f32 = f32bits"40000000"
  let sum:f32 = float.soft.f32.add a b
  let product:f32 = float.soft.f32.mul sum b
  return product
end
```

Os bits das constantes representam 1.5 e 2. O resultado canônico é
`{"bits":"40e00000"}`, ou 7 em binary32. A fonte usa bits explícitos; escrever
um literal decimal não está implementado nesta extensão.

Com o binário Rust compilado:

```powershell
ailig-validator run-g-bounded-transaction-0.3 ailig/examples/soft_float_bounded.ailig demo main '[]' 1024
```

O último argumento limita a capacidade lógica de valores vivos. O exemplo usa
16 bytes nesse contador. Isso não mede a RAM física do processo hospedeiro.

Em Python, o mesmo caminho é `run_g_bounded_transaction_0_3`, em
`ailig.g_bounded_transaction_0_3`. Os testes comparam a transação inteira,
incluindo fonte, source map, corpo, trace, resultado e hashes.

## Superfície disponível

- Constantes `const.f32`/`const.f64`, com objeto contendo somente `bits`.
- `add`, `sub`, `mul`, `div`, `neg`, `abs`.
- `eq`, `ne`, `lt`, `le`, `gt`, `ge`, com resultado booleano.
- Parâmetros tipados e retorno no mesmo frontend bounded.
- Arredondamento RNE por operação, subnormais e zeros assinados preservados.
- Um NaN quiet positivo canônico por largura; outros NaNs serializados são rejeitados.
- Formatação e recompilação preservam o programa canônico.

A admission set `soft_float_bounded_0_4` registra a extensão separadamente.
O congelamento compartilhado de 141 operações permanece igual. A matriz de
compatibilidade registra as novas operações como extensões não promovidas.

## Limites e próximos aceites

O frontend estruturado agora admite os mesmos opcodes, literais e argumentos
f32/f64. Blocos, branches, junções e chamadas executam com recibos canônicos
idênticos em Python e Rust. A admission set `soft_float_structured_0_4` mantém
a extensão separada das 141 operações congeladas.

O exemplo `ailig/examples/soft_float_structured.ailig` exporta `choose`: quando
o argumento booleano é verdadeiro, chama `double`; caso contrário, retorna o
valor original. O teste `ailig/tests/test_float_structured_0_4.py` mostra o comando
`run-g-structured-transaction-0.3`, os argumentos canônicos e limites explícitos.
Os valores compostos do executor linked preservam os bits, inclusive zero negativo
em uma tupla dentro de `result`; a derivação de recursos é comparada nas duas
implementações. A capacidade em bytes continua lógica, sem medir RAM física.
Acesso físico à memória ainda precisa de implementação e conformance próprias.

Também permanecem pendentes predicados de classificação na linguagem, conversões,
parsing decimal e a avaliação de promoção. O contrato candidato mais amplo em
`ailig/spec/FLOATING_POINT_REPRODUCIBLE_0_4.md` distingue essas etapas.

Validação local atualizada: 62 testes relacionados aprovados, incluindo 28 vetores esperados
passando por compilação e execução nas duas implementações, testes negativos de
tipo/modo/NaN e orçamento, mais regressões do frontend e da compatibilidade.
Os resultados locais não substituem os cinco workflows no commit final.
