# ADR-0001: IR canonica em varios niveis

Status: aceita em 2026-07-18.

## Contexto

AILIG precisa preservar intencao e contratos em alto nivel e ainda representar boot,
memoria, ABI e hardware em baixo nivel. Uma unica IR achatada perderia informacao ou
ficaria impraticavel para backends.

## Decisao

Adotar AILIG-CIR como formato normativo extensivel por perfis/dialetos e AILIG-LIR
como lowering verificavel. AILIG-G e AILIG-Graph/Patch convergem para a CIR.
MLIR, LLVM, WebAssembly e SPIR-V sao backends ou inspiracoes, nunca a fonte
normativa. Os nomes foram estabilizados pelo ADR-0006.

## Consequencias

- Conversoes precisam declarar invariantes preservadas.
- IDs e hashes devem sobreviver a edicoes que nao alterem semantica quando possivel.
- Ferramentas devem compreender interfaces genericas, nao todos os dialetos.
- O projeto aceita maior custo inicial em troca de evolucao e auditabilidade.
