# Flow 0.5 · verificação independente

O binário Rust instalado compila texto Flow em JSON, executa programas
sem importações e reproduz recibos offline. Não inicia provedores por
meio destes comandos. Na raiz da instalação Linux, execute

```sh
bin/ailig flow-0.5 check examples/m7_base.flow
bin/ailig flow-0.5 run examples/m7_base.flow
```

Para fontes hosted use `flow-0.5 check SOURCE BINDINGS` e
`flow-0.5 replay SOURCE BINDINGS RECEIPT`. BINDINGS é um objeto JSON
por nome de importação. RECEIPT é o recibo completo do Flow. Ambos usam
bytes canônicos UTF-8 sem quebra de linha final. Para uma fonte sem
importações, forneça o objeto vazio em BINDINGS. Os limites são 64 KiB
de fonte ASCII, 4 MiB de vínculos e 17 MiB de recibo externo. O limite
acumulado dos recibos de efeitos continua em 16 MiB.

O comando replay exige concordância do programa, eventos consumidos,
ordem, argumentos, resultados, falhas e hashes. Reproduz os kernels de
relógio, leitura e criação pelos validadores Rust 0.4. Para processos e
TCP valida o formato, a identidade e os limites das observações. Uma
observação consistente não prova a identidade do par nem do executável.
Uma falha válida pode ser reproduzida com sucesso. Consulte status no
recibo. O comando run devolve código 1 em caso de base_error.

## Execução pelo operador

O host confiável mantém o caminho absoluto do binário validado, a base
privada e os provedores. O controle de aprovação fornece o SHA-256 do
programa compilado previamente revisado. O executor não deve aceitar esse
valor da própria fonte, de ferramentas de IA ou de um cliente externo.

```python
from ailig.flow_verified_0_5 import execute

def dispatch(text, bindings, providers, journal, session, binary, approved_digest):
    return execute(text, bindings, providers, journal=journal, session=session,
                   binary=binary, approved_sha256=approved_digest)
```

A compilação Python precisa corresponder à aprovação e à saída do
compilador Rust antes da primeira reserva. O diário 0.4 retém a
responsabilidade pelo despacho. Após o retorno, o adaptador compara
o replay Python e Rust sem reenviar operações. Cada verificação externa
tem prazo próprio de 30 segundos. O prazo do fluxo cobre o despacho.
Em caso de UnconfirmedFlow, consulte journal.recover(session). Também
consulte o diário em caso de interrupção do despacho. Não repita
automaticamente efeitos com resultado incerto.

Os exemplos instalados calculam a identidade localmente apenas para
fixtures controladas. A aprovação não vincula por si só a implantação,
a política de rede ou a identidade de processos. A promoção da ABI depende
da revisão dessas fronteiras, da recuperação persistente e dos critérios
de plataforma. O adaptador acima mantém as autoridades em Python. O [host nativo](AILIG_M7_NATIVE_HOST_0_5.md) oferece despacho independente em Rust.
