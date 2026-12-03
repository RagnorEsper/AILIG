# Diagnosticos AILIG bootstrap 0.1

O compilador AILIG-G emite falhas como um unico objeto JSON em `stderr` e retorna
codigo 2. O envelope inicial e:

```json
{"schema":"ailig.diagnostic/0.1","phase":"g-parse","code":"unknown_value","line":4,"column":15,"end_column":35,"message":"unknown value left"}
```

Fases atuais: `source-read`, `g-parse` e `cir-validation`. Diagnosticos do parser tem
linha e colunas 1-based. `column` e inclusiva e `end_column` e exclusiva; ambas contam
caracteres Unicode, nao bytes UTF-8. Os campos de coluna sao opcionais para produtores
que so conhecem a linha, preservando compatibilidade. Validacao CIR usa `path` JSON.
`code` e destinado a automacao, enquanto
`message` e humano e pode ganhar redacao melhor dentro da serie 0.x. Nenhum erro deve
produzir CIR parcial em stdout.

Codigos `g-parse` atuais:

- `invalid_header`, `missing_module`, `invalid_identifier`, `unsupported_profile`;
- `invalid_declaration`, `duplicate_value`, `literal_type_mismatch`,
  `literal_out_of_range`;
- `unknown_operation`, `operation_not_pure_expression`, `wrong_arity`, `unknown_value`;
- `duplicate_return`, `missing_return`, `statement_after_return`, `unknown_statement`.

A campanha mutacional `g_invalid_fuzz` exige que entradas alteradas sejam aceitas como
programas validos ou recusadas deterministicamente por esse envelope. Python e Rust
devem concordar em classificacao, codigo, linha, coluna inicial e coluna final.
