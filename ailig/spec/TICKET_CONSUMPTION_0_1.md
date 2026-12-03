# AILIG Ticket Consumption 0.1

Depois da verificacao integral, o ticket e reservado por criacao exclusiva em
`consumed-tickets/<ticket_sha256>.json`. O recibo e sincronizado antes do sucesso.
Reuso sequencial ou concorrente falha; incerteza apos reserva queima o ticket de modo
fechado. Esta fronteira nao chama ferramentas nem executa efeitos.
