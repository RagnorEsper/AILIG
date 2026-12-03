# AILIG Principal Proof 0.1

`ailig.principal-proof/0.1` prova posse de uma chave Ed25519 para uma acao e audiencia
especificas. A assinatura cobre o JSON canônico sem `signature` e `proof_sha256`.

- `principal` deriva de `SHA-256(public_key_bytes)` conforme `ailig.principal/0.1`.
- `nonce` possui 256 bits e deve ser emitido pelo verificador.
- `issued_at` e `expires_at` sao segundos Unix e a janela maxima e 300 segundos.
- `signature` e verificada criptograficamente sobre schema, identidade, audiencia, acao,
  nonce e janela temporal.
- `proof_sha256` identifica todo o envelope, incluindo a assinatura.

O validador puro nao consulta relogio nem guarda estado. Aceitacao runtime deve ainda
exigir horario atual dentro da janela e consumir o nonce uma unica vez. Sem essas duas
condicoes, um artefato valido criptograficamente ainda pode ser replayado.
