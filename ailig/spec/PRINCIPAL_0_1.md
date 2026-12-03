# AILIG Principal 0.1

`ailig.principal/0.1` estabelece uma identidade publica, deterministica e portavel para
agentes e operadores do CDBOS. Esta versao define identidade; ela ainda nao constitui
autenticacao nem prova de posse da chave privada.

## Forma canonica

- `algorithm` deve ser `ed25519`.
- `public_key` contem exatamente 32 bytes codificados como 64 digitos hexadecimais
  minusculos.
- `principal` e `principal.` seguido pelos primeiros 32 digitos de
  `SHA-256(public_key_bytes)`.
- `principal_sha256` e o SHA-256 do JSON canonico do artefato sem esse proprio campo.
- Campos extras, maiusculas, algoritmos desconhecidos e identidades nao derivadas sao
  rejeitados de modo fechado.

O identificador curto serve como nome estavel e verificavel, enquanto o hash integral
identifica a declaracao completa. O proximo protocolo devera provar posse da chave por
assinatura sobre desafio/ticket canonico antes de qualquer autorizacao.
