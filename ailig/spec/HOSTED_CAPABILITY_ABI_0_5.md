# ABI de capacidades hosted · Flow 0.5

O contrato cobre o limite lógico entre programa e host. Os provedores
continuam experimentais. A extensão não altera a ABI binária do backend,
o núcleo compartilhado nem o freeze 0.3.

## Interface

A [fonte](AILIG_M7_FLOW_SOURCE_0_5.md) declara `profile hosted` e
`import nome tipo`. Cada nome corresponde exatamente a um vínculo do host
com tipo, artefato e argumentos. A compilação rejeita vínculos faltantes,
extras e de tipo diferente. A representação é `ailig.flow/0.5`. Nenhum
descritor, autoridade ou segredo entra no acumulador. A instrução
`effect nome` executa somente quando alcançada, na ordem do fluxo, inclusive
dentro de chamadas, condições e repetições. A entrada é o vínculo revisado.

| Tipo | Resultado de sucesso | Escopo |
|---|---|---|
| [clock](HOSTED_CLOCK_ABI_0_4.md) | substitui o acumulador pelo u64 do kernel | observações de relógio autorizadas |
| [read](HOSTED_FILE_READ_ABI_0_4.md) | substitui pelo u64 do kernel | leitura limitada sob raiz aprovada |
| [create](HOSTED_FILE_CREATE_ABI_0_4.md) | preserva o acumulador em `created` | criação exclusiva aprovada pelo operador |
| [process](AILIG_M7_RESOURCES_0_5.md) | código de saída u64, inclusive não zero | um filho direto com argumentos fixos |
| [network](AILIG_M7_RESOURCES_0_5.md) | resposta u64 | uma requisição e uma resposta de oito bytes big-endian em TCP conectado |

O recibo `ailig.flow-receipt/0.5` vincula o hash canônico do programa,
eventos ordenados com nome e recibo interno, estado, valor e falha.
O estado normal é `succeeded`. Erros da biblioteca produzem `base_error`.
Falha de criação propaga o estado do provedor. Os demais erros de efeito
produzem `failed`. Processos e TCP identificam a operação e o código de
falha. A primeira falha encerra o fluxo. Erros de admissão ou de persistência
podem impedir a produção de um recibo.

## Autoridade e recuperação

Os contratos de [sequenciamento](AILIG_M7_HOSTED_FLOW_0_4.md),
[verificação](AILIG_M7_VERIFIED_FLOW_0_5.md), [execução](AILIG_M7_NATIVE_HOST_0_5.md)
e [aprovação](AILIG_M7_PROTECTED_HOST_0_5.md) definem os formatos internos,
limites e transições de estado. O replay valida a sequência sem autorizar
uma execução. Somente o host Rust incorporado oferece o protocolo protegido.

No modo protegido o operador assina o manifesto de admissão por até 300 s.
A sessão tem prazo de até 60 s. O destino TCP é loopback. Cada efeito exige
reserva persistente antes do despacho. Cancelar uma tarefa exige aguardar
seu término. A perda de confirmação mantém a cobrança e deixa o resultado
incerto. É proibido repetir automaticamente o efeito. A auditoria exige a
assinatura de conclusão do runtime, distinta da aprovação.

O operador controla chaves, relógio, executáveis, conexões e armazenamento
privado. Estão fora do escopo descendentes, rede externa autenticada, sandbox,
quota física, proteção contra restauração do diário e tolerância geral a
falhas de energia. Mudanças incompatíveis exigem nova versão do contrato.
