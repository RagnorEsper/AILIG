# Flow 0.5 · processos e rede

Extensão experimental do perfil hosted no interpretador Python e no [host Rust](AILIG_M7_NATIVE_HOST_0_5.md). A fonte
[m7_resources.flow](../examples/m7_resources.flow) usa um processo e uma
troca TCP. Na instalação Linux, execute
`python -m ailig.hosted_resources_0_5`. O teste cria um processo local
de saída zero e uma conexão de loopback, envia 40, recebe 41 e retorna 42.

## Contrato do operador

O operador prepara os vínculos e concede cada provedor para um único uso.
O código abaixo recebe do host o diretório, a conexão TCP já estabelecida,
o comando aprovado, o banco privado e a identidade da sessão.

```python
from ailig import hosted_resources_0_5 as resources, g_flow_0_5 as source
from ailig.hosted_flow_0_4 import Journal

def run(text, command, directory, stream, database, session):
    job = resources.binding("process", "worker")
    channel = resources.binding("network", "service", 40)
    program = source.compile(text, {"job": job, "channel": channel})
    with resources.Process(job, command, cwd=directory) as process, \
         resources.Network(channel, stream) as network:
        return Journal(database, 100).execute(
            program, {"job": process, "channel": network}, session)
```

- Process exige uma tupla fixa com caminho absoluto do executável e argumentos
  definidos pelo operador. O diretório também é absoluto. O processo recebe
  ambiente vazio e fluxos padrão descartados. Não há shell implícito. O u64
  devolvido contém o código de saída, inclusive quando diferente de zero.
  O operador deve escolher um executável confiável que não crie descendentes.
  A limpeza encerra e aguarda somente o filho direto. Não há sandbox.
- Network assume a posse exclusiva de um socket TCP conectado e invalida
  o objeto original via detach. O operador é responsável pelo destino,
  autenticação e exclusividade, sem descritores duplicados. Uma requisição
  u64 fixa e uma resposta u64 usam oito bytes cada em ordem de rede.
  O provedor fecha a conexão após a troca, falha ou revogação. A fonte não
  escolhe endereços nem inicia conexões.
- Cada vínculo congela tipo, nome de capacidade e requisição. O digest
  não autentica o binário ou o par remoto. As autoridades vivem fora do
  programa e o operador precisa conferir a intenção antes de concedê-las.
  Os formatos anteriores e os demais perfis rejeitam essas importações.

## Limites e recuperação

O prazo local padrão é 5000 ms, configurável entre 1 e 60000 ms. Vale o
menor prazo entre fluxo e provedor. A espera consulta cancelamento e
revogação em intervalos de até 20 ms. Inicialização, escalonamento e limpeza
do sistema operacional podem exceder o prazo. O provedor é consumido
mesmo após falha. O encerramento do gerenciador de contexto revoga a
autoridade. Em chamadas concorrentes, somente uma pode usar o recurso.

Os códigos são timeout, cancelled, revoked, consumed, io_error, short_reply
e terminated. O diário conserva a reserva antes da chamada. Cancelamento
ou expiração global podem interromper o fluxo após gravar o recibo interno.
O operador pode consultar recover(session). Uma falha ou ausência de
confirmação não garante ausência de efeito. Não há nova tentativa automática.
Replay reconstrói as decisões sem processos ou sockets e verifica consistência
dos recibos, sem atestar a origem das observações.
