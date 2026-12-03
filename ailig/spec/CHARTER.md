# Charter AILIG 0.x

## Missao

Criar uma plataforma linguistica verificavel e independente de sistema legado,
capaz de representar progressivamente programas, servicos, agentes, drivers e o
futuro kernel CDBOS.

## Objetivo final e escopo da entrega — 2026-10-30

AILIG deve ser uma linguagem de programacao de sistemas completa, concebida para
que IAs escrevam, analisem, modifiquem e compilem kernels, drivers, bibliotecas,
servicos e aplicativos do CDBOS. Nao se limita a uma DSL de tarefas, formato de
chamadas de ferramentas ou camada de orquestracao de software existente.

A entrega deste projeto e a linguagem, sua semantica, compiladores, ferramentas,
documentacao e evidencias de conformidade. Nao e necessario entregar um kernel,
drivers de producao ou um catalogo de aplicativos para concluir a linguagem.
Fixtures minimas de hardware, boot e programas podem demonstrar capacidades da
linguagem; nao devem transformar o trabalho em implementacao do sistema operacional.

Os perfis `systems` e `freestanding` devem permitir expressar codigo de baixo nivel:
layout e alinhamento previsiveis, memoria e espacos de enderecamento, ponteiros,
atomics e ordenacao, volatile, MMIO, interrupcoes, operacoes especificas do
processador, ABI, secoes e ligacao, entrada/startup e politica de falha explicitas.
A execucao freestanding nao pode exigir um OS externo, coletor de lixo, allocator
ou runtime rico obrigatorios. Backends e ferramentas de bootstrap podem usar
tecnologias existentes; o programa final nao deve precisar delegar partes essenciais
do kernel ou driver a outra linguagem por falta de expressividade da AILIG.

Compatibilidade com aplicativos, APIs ou sistemas legados nao e requisito do alvo
final. Contratos fisicos do hardware continuam sendo requisitos dos alvos suportados.
O design prioriza representacao estruturada tipada para IA, diagnosticos e efeitos
explicitos, com projecao humana auditavel. Facilidade para IA, confiabilidade e
eficiencia precisam de evidencias; nao sao garantias implicitas do formato.

Capacidade de expressar operacoes privilegiadas nao concede autoridade para
executa-las. Permissoes, validacao e isolamento permanecem explicitos. Esse objetivo
nao altera os schemas, a semantica congelada nem promove recursos ainda incompletos.
O estado implementado deve continuar separado do objetivo final na matriz normativa
e nos gates de release. Fechar os gaps atuais nao comprova, sozinho, esse objetivo.

## Principios obrigatorios

1. A semantica pertence ao CDBOS; backends sao substituiveis.
2. A IA propoe; validadores deterministas autorizam a forma executavel.
3. Todo efeito externo e toda capacidade devem ser explicitos.
4. A representacao canonica e versionada, normalizavel e identificada por hash.
5. Toda mudanca e uma transacao vinculada ao hash da base.
6. Evidencia e dado estruturado, nao apenas texto de log.
7. Recuperacao, rollback e diagnostico basico nao dependem de modelo de IA.
8. A forma de maquina sempre possui visualizacao humana auditavel.

## Objetivos da versao 0.x

- Definir AILIG-CIR, AILIG-G e AILIG-Evidence.
- Estabelecer uma unica linguagem com perfis `pure`, `hosted`, `systems` e
  `freestanding`, preservando a mesma semantica central.
- Priorizar representacao canonica tipada para IA e manter AILIG-G como projecao
  humana bidirecional e sem perda.
- Validar estrutura, tipos basicos, efeitos, capacidades e contratos simples.
- Manter e ampliar interpretadores de referencia executaveis independentes em Python/Rust.
- Permitir que Codex e modelos locais proponham patches pequenos por schema.
- Produzir corpus de conformidade positivo, negativo e diferencial.

## Nao-objetivos do bootstrap atual

- Compilar ou carregar codigo em kernel-space.
- Substituir Rust, LLVM, MLIR, WebAssembly, Linux ou Windows imediatamente.
- Treinar um foundation model do zero.
- Implementar GUI, package manager de internet ou compatibilidade Win32/POSIX.
- Prometer rollback fisico de efeitos irreversiveis.

Esses limites protegem o bootstrap 0.1; nao removem do objetivo da linguagem os perfis
de baixo nivel. Kernel e firmware somente comecam depois dos gates systems/freestanding.

## Governanca

- Mudancas semanticas exigem ADR.
- Schemas permanecem fail-closed: campos e operacoes desconhecidos sao recusados.
- Exemplos validos e invalidos fazem parte da especificacao executavel.
- Codigo copiado exige registro de origem, licenca e modificacoes.
- A versao 0.x pode quebrar formato; a 1.0 exigira politica formal de evolucao.
