# Flow 0.5 · aprovação, conclusão e auditoria do host protegido

O modo protegido é uma API Rust incorporada. A CLI comum não emite
assinaturas. O host confiável controla as chaves públicas, uma identidade
de implantação de 32 bytes, as concessões, a fonte revisada e a raiz
privada. A chave do operador fica fora do executor. Os valores fixos dos
[testes](../validator-rs/tests/flow_host_0_5.rs) servem apenas como vetores.

## Decisão do operador

1. Configure flow_host_0_5::trust::Policy com chaves Ed25519 distintas
   para operator e runtime. Crie uma raiz nova com Policy::initialize.
   O arquivo de quota vincula as chaves, a implantação e o modo de admissão.
   Ao reabrir, use Journal::open. Um diário protegido rejeita despacho comum.
2. Prepare o programa e a Session conforme o [contrato do host](AILIG_M7_NATIVE_HOST_0_5.md).
   A sessão possui os grants e limita a duração monotônica a 60 segundos.
   Use identificador inédito e não reutilize raízes nem restaure quotas.
3. Policy::preview produz ailig.flow-approval/0.5, com identidade do
   programa, sessão, implantação, chaves, diretório, quota, prazo, janela
   de admissão e escopo de cada grant. O operador revisa programa e
   manifesto. Assine os 64 bytes ASCII do SHA-256 hexadecimal minúsculo
   obtido por identity sobre o manifesto canônico. trust::signed
   associa o manifesto à assinatura, representada por 64 octetos.
4. Policy::execute recompõe o manifesto e verifica a assinatura estrita,
   a chave do runtime e o intervalo de admissão [issued, expires), em
   segundos Unix, de até 300 segundos. Grava a aprovação antes do primeiro
   despacho. Verifica a janela antes de cada reserva e de cada chamada.
   Expiração não desfaz uma chamada já iniciada.

## Vínculos por provedor

| Provedor | Escopo adicional à identidade do import |
|---|---|
| Relógio | Artefato, época, operações concedidas, chamadas disponíveis e validade |
| Leitura | Artefato, época, raiz configurada, capacidade, limites de chamadas e bytes e validade |
| Criação | Raízes de saída e estado, sessão, nonce e intenção autorizada pelo CreateStore |
| Processo | Executável absoluto regular de até 256 MiB, digest do arquivo, argumentos e diretório de trabalho |
| TCP | Endereços e portas de ambas as pontas do socket já conectado, restritos a loopback |

O hash do executável é verificado novamente antes da reserva. O operador
deve impedir trocas concorrentes de executáveis, bibliotecas, argumentos
externos e diretórios. A assinatura não atesta a identidade do processo
remoto. Para TCP o operador fornece uma conexão exclusiva já verificada.
Não há DNS, redirecionamentos ou acesso a destinos externos no modo assinado.

## Conclusão e recuperação

Após o despacho, o host compara o resultado com o replay offline e assina
ailig.flow-completion/0.5. O documento liga o instante de admissão aos
hashes da aprovação, do recibo e do diário recuperado, incluindo as
reservas. A assinatura usa a chave do runtime e a mesma codificação.
Policy::audit verifica as duas assinaturas, o domínio de confiança,
a janela histórica e o replay sem chave privada nem novos efeitos.
Uma conclusão válida pode atestar uma falha do programa. Confira status.

Task::spawn em std::thread::scope executa a mesma política fora da thread
chamadora. is_finished consulta a conclusão, cancel sinaliza parada e join
recupera o resultado. Descartar a tarefa pendente solicita cancelamento.
O escopo aguarda o trabalhador. Não há interrupção forçada de syscall.

Em caso de queda, recusa, timeout ou cancelamento, Journal::recover
permite inspecionar as reservas e os recibos presentes. Uma reserva sem
recibo permanece incerta e consome quota. Uma sessão sem assinatura de
conclusão não passa na auditoria mesmo que seja possível reproduzir seus
recibos. Nenhuma dessas consultas autoriza uma nova tentativa.

## Limites de confiança

O host, o relógio de parede, as chaves e o armazenamento privado são
pré-condições. O operador deve proteger o diário, que contém dados lidos,
argumentos e caminhos. O protocolo não detecta restauração integral de
uma cópia antiga, comprometimento do host ou extravio de chave privada.
O escopo não inclui sandbox, quota física de disco, TLS, serviços de IA,
UI, acesso a rede externa ou prova geral de resistência a quedas de energia.
