# AILIG-G Function Formatting 0.2

Status: contrato bootstrap normativo de apresentação.

`ailig fmt SOURCE|PROJECT` projeta a IR semântica funcional para uma forma textual
canônica: LF, indentação de dois espaços, ordenação validada, espaço após vírgulas e
newline final. Comentários e linhas vazias não semânticas são removidos nesta versão.

`ailig fmt --check TARGET` não escreve; retorna 0 quando a fonte já é canônica e 1
quando há drift. A aplicação usa substituição atômica com flush do arquivo e diretório.

Os gates exigem idempotência byte a byte, CIR idêntica antes/depois, cobertura de
literais/operações/chamadas/retorno, arquivo ou projeto e API Rust sem subprocesso.
