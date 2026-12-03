# AILIG Ticket Verification 0.1

O verificador de ticket e uma fronteira somente leitura para o futuro broker. Ele exige:

1. ticket estrutural e criptograficamente hash-bound valido;
2. principal, namespace e capability iguais ao pedido do chamador;
3. `issued_at <= now < expires_at`;
4. record duravel presente sob o hash da decisao;
5. record integralmente valido contendo exatamente o mesmo ticket.

Sucesso apenas devolve o ticket verificado. Nenhuma ferramenta, processo, arquivo ou
dispositivo e acionado nesta fase.
