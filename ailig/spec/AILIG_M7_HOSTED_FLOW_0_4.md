# Fluxos hosted 0.4

A API experimental Python compõe artefatos tipados AILIG já validados.
O fluxo externo escolhe o próximo efeito pelo resultado de um kernel.
A captura dentro de cada kernel continua na entrada. O perfil é somente
`hosted`. O documento não contém caminhos do operador, concessões ou
credenciais. Apenas o host confiável cria autoridades e escolhe a base privada.

Na instalação Linux, execute `python -m ailig.hosted_flow_0_4` a partir
do prefixo. O exemplo lê cinco bytes e consulta o relógio em cada uma
de duas chamadas. A outra alternativa lê novamente. O exemplo usa uma
base temporária de teste. Na aplicação, mantenha o diário entre sessões.

```python
from ailig import hosted_flow_0_4 as flow

def run(examples, db_path, session, reader, timer):
    program = flow.example(examples)
    journal = flow.Journal(db_path, quota=100)
    receipt = journal.execute(program, {"input": reader, "timer": timer},
                              session, timeout_ms=5000)
    flow.replay(program, receipt)
    return receipt["value"], receipt["status"]
```

## Gramática e execução

O objeto tem schema `ailig.hosted-flow/0.4`, profile `hosted`, imports e
functions. Cada tabela contém de 1 a 16 nomes ASCII iniciados por letra
minúscula e seguidos por até 47 letras minúsculas, dígitos ou sublinhados.
Cada import contém kind, artifact e arguments. O host associa o mesmo nome
a ClockAuthority, NativeFileAuthority ou OperatorCreateProvider. O último
exige a aprovação exata anterior ao fluxo, incluindo argumentos, sessão
de publicação e nonce. A sessão do diário é distinta.

Cada função é uma lista não vazia de até 64 instruções. A entrada é main.
O acumulador u64 começa em zero e atravessa chamadas e repetições.

| op | campos adicionais | comportamento |
|---|---|---|
| effect | import | clock ou read substitui o acumulador pelo u64 do kernel. create preserva o valor |
| call | function | executa o bloco nomeado e retorna |
| repeat | count, body | executa de 1 a 64 vezes |
| if_eq | value, then, else | compara com um u64 e executa apenas um bloco |

A validação inclui todos os ramos e funções. O orçamento de expansão por
função é 128 instruções incluindo as duas alternativas, com profundidade
máxima 12. O programa canônico admite até 4 MiB e os recibos internos
somados até 16 MiB. Um excesso de saída pode ocorrer após um efeito.
Falha, conflito ou incerteza encerram o fluxo. Exceções de autoridade,
tempo ou transporte interrompem a execução. O prazo é cooperativo entre
importações e não interrompe uma operação bloqueada do provedor.

## Persistência e confiança

Use um arquivo SQLite privado por domínio de quota, fora das raízes de
leitura e publicação. O operador controla acesso e retenção. Cada importação
reserva uma unidade em transação imediata antes do despacho, mesmo que
o provedor tenha cache ou que haja falha posterior. A quota não mede bytes
nem chamadas internas. Os limites próprios do provedor continuam aplicáveis.
Alterar o limite ao reabrir a base é rejeitado. A sessão é de uso único.
O cancelamento aceita um evento do host com is_set().

Após interrupção, `journal.recover(session)` retorna as reservas em ordem.
Um recibo nulo indica resultado desconhecido, inclusive se a interrupção
antecedeu o despacho. Não há nova tentativa automática nem restituição de
quota. Para publicação, consulte também o diário nativo da aprovação.
Os recibos podem guardar dados lidos. Replay verifica consistência, ordem,
argumentos e decisões sem consultar provedores. Não é atestado de origem
ou autorização. Substituição ou restauração da base pelo operador pode
alterar a contabilidade. Não há promessa de sandbox ou quota física.
