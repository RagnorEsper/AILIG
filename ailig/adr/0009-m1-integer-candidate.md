# ADR 0009 — candidato inicial de operações inteiras M1

Status: experimental, não promovido; decisões limitadas ao candidato de referência.

Iniciar M1 por semântica explícita de bits e resto. AND/OR/XOR operam sobre os
bits da largura declarada; shift esquerdo descarta bits excedentes, shift direito
signed propaga sinal e unsigned preenche zero. Contagem deve estar em [0, largura).
Resto usa quociente truncado para zero; divisor zero falha. MIN % -1 retorna zero
sem computar divisão checked intermediária. Booleanos não são inteiros de entrada.

Atualização 2026-11-02: a fatia experimental agora tem implementação Python/Rust,
integração CIR/fonte e testes diferenciais. O contrato SYSTEMS_INTEGER_0_4.md
fixa contagem u32 e modos explícitos de aritmética/conversão. A admissão separada
não altera o núcleo congelado. Promoção e conclusão de M1 exigem gates próprios;
não se deve interpretar a presença de opcodes como prontidão de sistemas.

M1 também exige conversões/modos aritméticos, tipos nomeados/recursivos, dispatch,
fluxo e execução duradoura e projeções por perfil. Esta fatia não conclui M1.
