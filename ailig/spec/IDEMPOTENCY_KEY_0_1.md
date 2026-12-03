# AILIG Idempotency Key 0.1

Identidade pura de um pedido mutavel futuro. A chave e o hash canonico de principal,
operacao, alvo e hash integral da requisicao. O mesmo pedido logico produz a mesma chave;
qualquer mudanca de dimensao produz outra.

Este artefato nao reserva a chave, nao concede capability e nao executa mutacao. O
journal duravel de reserva/resultado sera um gate separado antes do primeiro write.

O comando Rust `derive-idempotency-key PRINCIPAL OPERATION TARGET REQUEST` participa de
teste diferencial que exige os mesmos bytes canonicos produzidos pela API Python.

O journal experimental cria `idempotency-reservations/KEY.json` com exclusividade. Um
replay da mesma chave devolve o recibo existente; divergencia/corrupcao falha fechada.
Ele ainda nao registra resultado nem chama qualquer adaptador mutavel.

`ailig.idempotency-result/0.1` encerra a reserva apenas como simulacao, exige
`changed=false` e nao aceita payload. Criacao e exclusiva; replay devolve o mesmo recibo.

`pending()` apenas lista hashes de reservas validas sem resultado. Valida todos os
arquivos encontrados e falha fechado em corrupcao; nao completa nem remove registros.
