# Próximos contratos nativos M10-B/C (proposta, não implementados)

O suporte linear a slice<u8> já permite transportar intervalos reais.
O objetivo seguinte é permitir que as rotinas AILIG percorram esses
intervalos e gerenciem seu armazenamento sem delegar a lógica a C.
Não confundir uma proposta com o aceite de uma implementação.

## Iteração limitada

- Preservar o formato acíclico 0.4: não aceitar um backedge arbitrário.
- Reutilizar as semânticas do plano
  `ailig/structured_conditional_loop_0_4.py` (predicado antes de cada
  passo, máximo de passos, predicado final, completed/fuel-exhausted)
  e os invariantes de `structured_memory_conditional_loop_0_4.py`.
  Esses planos hospedados não são hoje módulos de memória nativos.
- Definir uma representação versionada de iteração nativa, com estado
  tipado explícito (incluindo cursor, extensão, combustível e
  acumuladores), verificação do limite e retorno distinguindo
  exaustão de conclusão. Em cada passo, preservar proveniência,
  extensão e propriedade dos buffers; nenhum loan escape ou atravesse
  realocação. Toda saída deve ter o estado final bem definido.
- Primeiro caso de aceite: normalização CRLF e terminador com
  leitura/escrita dos slices existentes, capacidade de saída
  comprovada e progresso de cursor. Em seguida, decodificação dos
  registros AILTOK01 e travessia da árvore JSON.
- Exigir igualdade com referência para entradas vazias, limites,
  fuel 0/1/máximo e terminação na última iteração; negativos para
  fuel insuficiente, escape, alias, acesso OOB e ciclo sem guarda.
  Reconstruir o leitor com a semente M9 e executar o resultado nativo.

## Heap e capacidades

- A anotação capability:heap identifica autoridade requisitada;
  não é, por si, uma concessão externa. O contrato de ABI deve ser
  explícito/versionado, não acrescentado silenciosamente ao ABI
  atual de (ref,u64). Uma opção é receber um grant de alocador no
  vínculo de módulo, com contexto e operações allocate/release;
  escolher a representação no desenho normativo.
- Contrato de allocate: tamanho/alinhamento validados, resultado
  distinto para falha, não fabricar endereço; sucesso entrega
  região exclusiva com extensão e identidade. release consome
  exatamente a região viva, revoga aliases e não pode ser repetido.
  Crescimento invalida endereços anteriores; sem conversão silenciosa
  de heap em stack. O provedor Linux pode usar mmap/munmap, mas a
  lógica de alocação não deve permanecer em C.
- Aceite: ausência de grant rejeitada; testar falha de reserva,
  alinhamento/overflow, duas alocações disjuntas, release de todas as
  regiões em todos os retornos e ausência de acesso após release.
  Promover borrowed_heap apenas quando ambos backends e todos os
  leitores reconstruídos executarem a alocação real e o gate negar
  ausência de autoridade. Não emitir callbacks implícitos pelo mero
  uso de --asm.

## Fechamento

Após esses contratos, implementar materialização de registros e
tabelas/DFS (layout_validate_tokens), árvore JSON/validação/emissão
(layout_process_cir) e análise/normalização/emissão M4/M9
(layout_freestanding_source). Remover cada import apenas quando a
ligação sem scopes.c comprovar que o percurso correspondente não
exige C; manter o limite de sistema operacional em assembly.
Sem benchmarks durante esta fase.
