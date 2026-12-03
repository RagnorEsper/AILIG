# AILIG Principal Acceptance 0.1

O aceitador stateful transforma uma `ailig.principal-proof/0.1` valida em um recibo
`ailig.principal-acceptance/0.1` antes que qualquer capability possa ser consultada.

1. Revalida integralmente a prova e a assinatura Ed25519.
2. Exige audiencia e acao iguais ao contexto solicitado.
3. Exige `issued_at <= now < expires_at` usando um horario fornecido pelo runtime.
4. Reserva `accepted/<nonce>.json` com criacao exclusiva e sem sobrescrita.
5. Persiste bytes e metadados antes de retornar o recibo.

O arquivo exclusivo e simultaneamente journal e marcador anti-replay. Se a escrita for
interrompida depois da reserva, o nonce permanece queimado: incerteza falha de modo
fechado. A implementacao ainda nao concede capabilities nem executa efeitos.

O recibo possui `proof_sha256`, principal, audiencia, acao, nonce, `accepted_at` e
`acceptance_sha256` recomposto sobre o JSON canônico sem o proprio hash. Python e Rust
validam o mesmo formato e podem compartilhar diretamente o diretorio `accepted/`.
