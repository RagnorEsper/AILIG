# M7 · Despacho nativo de Flow 0.5

A biblioteca Rust expõe `ailig_validator::flow_host_0_5`. Compilação,
execução dos cinco efeitos e recuperação podem ocorrer sem Python.
Os [testes de integração](../validator-rs/tests/flow_host_0_5.rs)
são exemplos completos de incorporação. A CLI oferece concessões apenas
para relógio e leitura. Criação, processo e TCP exigem um host Rust
que forneça objetos de autoridade diretamente.

## CLI do operador

Prepare SOURCE e BINDINGS conforme o [contrato de verificação](AILIG_M7_VERIFIED_FLOW_0_5.md).
Para a fixture m7_hosted.flow, o vínculo input contém o artefato e os
argumentos hosted_file com kind read. O vínculo timer usa hosted_clock
com kind clock. O pacote testa esse caminho com dados isolados.

```sh
ailig flow-0.5 check SOURCE BINDINGS
ailig flow-0.5 init-journal PRIVATE_DIR 100
ailig flow-0.5 dispatch SOURCE BINDINGS PRIVATE_DIR SESSION \
  --approved-sha256 APPROVED_DIGEST \
  --allow-read input workspace READ_ROOT READ_EPOCH \
  --allow-clock timer timer clock.monotonic-ns CLOCK_EPOCH
ailig flow-0.5 recover SOURCE BINDINGS PRIVATE_DIR SESSION
```

O operador seleciona a raiz absoluta de leitura, mantém o diretório
privado absoluto fora das raízes concedidas e usa identificadores
hexadecimais minúsculos de 32 caracteres para sessão e épocas.
O hash aprovado identifica os bytes canônicos do programa revisado,
sem a quebra de linha de impressão. A decisão de aprovar cabe ao
operador. Um hash fornecido pelo solicitante não concede autoridade.
A inicialização cria uma raiz nova uma única vez. O prazo da CLI é
30 segundos. Cada provedor admite até 64 chamadas internas, com limite
de 4 MiB para leitura. A quota do diário conta cada importação iniciada.

## Host incorporado

1. Compile com compile e revise o programa e os recursos específicos.
   Compare identity com o digest previamente aprovado no controle confiável.
2. Configure os objetos Grant. ClockAuthority e FileAuthority conservam
   limites e revogação próprios. Grant::create exige CreateStore, sessão,
   nonce e aprovação da intenção exata. O mesmo grant de criação devolve
   o resultado já observado ao ser repetido.
3. Grant::process recebe executável confiável absoluto, argumentos
   fixos e diretório absoluto. Apenas o filho direto é gerenciado.
   Grant::network recebe um TcpStream conectado exclusivo sem cópias.
   O host garante a identidade do par. Cada recurso é de uso único.
4. Session::execute consome as concessões. A sessão rejeita importação
   sem objeto correspondente, identidade divergente e prazo fora do
   intervalo positivo de até 60 segundos. Stop::cancel sinaliza cancelamento
   entre operações e durante a espera por TCP ou processo. Não há prazo
   rígido para chamadas bloqueantes, criação do processo ou limpeza.

## Ordem e recuperação

A raiz privada deve estar em sistema de arquivos local confiável com
exclusão de arquivos, locks e renomeação. O diário nativo é independente
do SQLite usado pelo adaptador Python. Não compartilhe uma quota lógica
entre os dois sem um serviço de contabilidade externo.

Cada sessão tem diretório exclusivo. O host adquire lock de alocação
sem espera, cria uma reserva numerada somente uma vez e sincroniza a
intenção antes do despacho. A reserva é conservadora mesmo quando
a intenção não chega a ser gravada. Contenção pode negar a tentativa.
Não remova posições do diário. O algoritmo pressupõe um prefixo contínuo.
A quota de 1 a 100000 importações não limita bytes, sessões vazias ou
espaço em disco. Arquivos são sincronizados e em Unix os diretórios
também. Não se promete resistência universal a perda de energia.

O recibo passa por arquivo temporário antes da renomeação. Journal::recover
confere as reservas e lista as observações. Recibo nulo indica incerteza.
Journal::replay e a CLI recover recompilam e verificam uma sequência
completa sem novas operações. Se houver erro, interrupção ou divergência,
preserve o diário e verifique também CreateStore antes de decidir qualquer
nova autorização. A recuperação não prova autenticidade de uma raiz
alterada por um terceiro e não protege contra restauração de backup.

O [modo protegido](AILIG_M7_PROTECTED_HOST_0_5.md) acrescenta aprovação
assinada, auditoria, tarefa assíncrona e escopo TCP local. A CLI comum
permanece restrita ao uso por operador confiável em diários comuns.
