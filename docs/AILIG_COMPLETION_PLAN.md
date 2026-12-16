> **Nota de 2026-12-01:** este é um **plano operacional histórico de
> 2026-10-28**, com proprietário antigo e estados de gaps daquele momento.
> O roteiro **ativo** é [AILIG_RESEARCH_AND_ROADMAP.md](../AILIG_RESEARCH_AND_ROADMAP.md)
> (M0–M11). Na origem `RagnorEsper/CDBOS-Parallel`, M0/M1 foram
> aceitos em SHAs próprios; M2 segue `in-progress` no PR #1 e a matriz
> atual da branch registra **três gaps**. Este arquivo conserva a história
> para auditoria; não use seus itens de `próximo passo` nem suas contagens
> como status corrente. Verifique `docs/AILIG_M2_ACCEPTANCE.json` e
> `project_memory/ACTIVE_HANDOFF_2026_12_01.md`.

# Plano de conclusão da AILIG

Data: 2026-10-28.

Status: plano operacional de continuação. Não é especificação normativa, prova de
execução nem declaração de Developer Preview concluída.

## Autorização e ponto de partida

O usuário autorizou trabalhar em **toda a lista de pendências, começando pela base
de execução**. Essa prioridade foi escolhida explicitamente em 2026-10-28.

Esta continuação parte do repositório solicitado pelo usuário,
`gitdev08/CDBOS-Parallel`, commit
`7bf0e25fd153ed72b4031c5f845720f566de81a8`, em cópia local separada, na branch
`codex/ailig-completion`. As transferências de proprietário e os SHAs registrados
em documentos históricos permanecem evidência daquela história; não mudam
automaticamente o destino de trabalho escolhido nesta conversa.

O objetivo é concluir incrementos verificáveis sem enfraquecer contratos, testes,
isolamento ou evidências. A autorização não transforma uma implementação parcial
em aprovação semântica e não substitui os critérios de promoção.

## Fontes de verdade e baseline

Ordem de autoridade:

1. Código executável e validadores.
2. Especificações e registries normativos em `ailig/spec/`.
3. Schemas e evidência verificados contra a árvore atual.
4. Resultados de CI vinculados ao commit exato.
5. Documentação do projeto e este plano.
6. Resumos operacionais em `project_memory/`.

Na base acima, `python -m ailig.normative_matrix_0_1 --check` foi executado com
sucesso. A evidência verificada tem hash
`b5864d6321d83f50320bf0a26f05812d10986a38262a61f65a1fff5ea110cf19` e mantém cinco
gaps semânticos. Esse resultado descreve a base, não valida alterações posteriores.

Trabalho já integrado que deve ser preservado:

- O congelamento compartilhado contém 141 operações estruturadas sem efeitos.
- Unicode scalar `char` já está implementado e integrado.
- A CI tem camadas interna e externa, cobertura por shards e isolamento de tentativa.
- O hosted vertical slice possui seu próprio contrato de readiness.

O readiness do slice em `parallel/experiments/hosted_vertical_slice` não conclui o
ABI hosted da linguagem. Seu núcleo original permite `stdout.write` e
`process.exit`; a infraestrutura de registry, replay e auditoria não fornece, por
si só, APIs gerais de arquivos, rede, clock ou processos filhos na CIR normativa.

Há listas históricas em documentos raiz e em `ailig/spec/NORMATIVE_MATRIX_0_1.md`
que ainda mencionam gaps já resolvidos. A matriz executável atual, os registries e
as implementações têm precedência. `project_memory/ACTIVE_HANDOFF_2026_10_11.md`
é o checkpoint de recuperação mais recente presente na base, embora o README de
project memory ainda aponte primeiro para 10/10.

## Gaps semânticos atuais

| Gap | Estado da base | Condição para fechamento |
| --- | --- | --- |
| `hosted-capability-abi` | Parcial | Interfaces tipadas de arquivo, processo, clock e rede ligadas a capacidades, execução e conformance |
| `systems-effects` | Parcial | Semântica de target, FFI/ABI, atomics, volatile e MMIO com limites explícitos e negativos |
| `ai-graph-patch` | Ausente | Identidades estáveis, patches locais tipados e projeção verificável entre forma de IA, CIR e AILIG-G |
| `floating-point` | Implementado: reproducible-soft; aceite de release depende da CI do HEAD | f32/f64, 82 opcodes nos quatro perfis, conformance Python/Rust e oráculo nativo; demais modos e libm ficam fora desta extensão |
| `reference-pointer-slice` | Parcial | Integração estruturada tipada, limites, lifetime e verificação de escapes por perfil |

Uma correção do executor, uma biblioteca externa ou um benchmark isolado não
fecha automaticamente algum desses gaps.

## Fase 1 — base de execução

Prioridade atual, anterior a efeitos mais amplos no computador.

### 1.1 Inicialização e resultados terminais

- Antecipar verificações possíveis de pedido, vínculo, lease e confiança à criação
  de processos.
- Separar espera bloqueante e publicação terminal para que um waiter não impeça
  cancelamento ou imposição de prazo.
- Publicar um único resultado terminal de forma idempotente, inclusive em corridas.
- Encerrar somente processos próprios em falhas de inicialização ou persistência.
- Preservar `shell=False`, comandos exatos permitidos, autoridade e journals.

Aceite: pedidos inválidos não chegam a `Popen`; espera concorrente permite o
watchdog agir; chamadas concorrentes produzem o mesmo resultado terminal; falhas
de observação e journal não deixam processo próprio sem acompanhamento.

Testes relacionados: `test_real_process_adapter`, `test_process_watchdog`,
`test_task_running`, `test_trusted_task_running`, `test_task_process_outcome`,
`test_process_identity` e `test_process_reconciliation`.

### 1.2 Imposição real de recursos por backend

O contrato de budget e a decisão de admissão não impõem limites no SO. O executor
deve declarar exatamente quais dimensões consegue fiscalizar e recusar contratos
hard que não consegue cumprir.

O backend Windows com **Job Objects está em desenvolvimento nesta continuação**.
Ele é uma etapa parcial da base. A presença do código ou de testes unitários não
declara pronto todo o backend nem fecha `hosted-capability-abi`.

Aceites por backend:

- Vincular o processo ao mecanismo de controle antes de permitir execução não
  supervisionada, evitando a janela de escape de descendentes.
- Provar os limites efetivamente suportados de processos, memória, CPU, saída e
  prazo, com resultado terminal verificável.
- Garantir cancelamento e limpeza da árvore de processos própria.
- Documentar e recusar dimensões não suportadas, incluindo limites de I/O quando
  o mecanismo escolhido não os puder impor.
- Exercitar pressão de recursos e preservação da capacidade de recuperação.

Bloqueios por plataforma devem permanecer explícitos. Windows exige testar a API
real de Job Objects. Linux requer um mecanismo disponível e delegado, como cgroups
quando necessário; uma declaração de budget ou um limite por processo não prova
isolamento agregado da árvore inteira.

Testes existentes de contrato: `test_resource_budget`, `test_task_admission` e
testes de capacidade/escalonamento. Eles precisam ser complementados por testes
reais do backend; não substituem essa prova.

## Fase 2 — completar semântica independente do host

O roteiro de recuperação recomenda `floating-point` como próximo gap semântico.
Pode avançar depois da correção operacional ou em paralelo quando não competir
pelos mesmos contratos.

Definir antes de implementar:

- Representação e serialização canônica de f32/f64.
- Arredondamento, conversões, comparação, overflow e tratamento de NaN/inf.
- Política de signed zero e reprodução entre runtimes.
- Sintaxe AILIG-G, tipos/operações CIR, diagnósticos e limites.

Aceite: vetores de extremos e negativos, round-trip, interpretação independente
Python/Rust e recibos equivalentes. O modo escolhido deve ser normativo; excluir
uma operação do subconjunto não equivale a implementá-la.

## Fase 3 — ABI hosted e bibliotecas

Dependências: base de execução, contratos de autoridade e tipos/erros já
implementados. Não iniciar pela exposição de shell arbitrário.

- Congelar interfaces tipadas de arquivos, processos, clock e rede.
- Definir capacidades, alvos, limites, revogação, erros e cancelamento.
- Ligar as interfaces ao frontend, CIR, validação e executor.
- Reutilizar raízes explícitas, consumo durável de tickets e evidências existentes.
- Preservar o núcleo compartilhado sem efeitos como contrato separado.

Aceite: caminhos permitidos e proibidos, limites de tamanho, prazo, revogação,
falhas externas e ausência de efeitos sem autorização; conformance real nas
plataformas suportadas. Acesso a arquivos precisa tratar traversal, links e
concorrência. Rede precisa de escopo de destino e limites verificáveis.

SQLite, cliente do Qwen e interface gráfica podem ser bibliotecas ou adaptadores
sobre esse ABI. Cada integração tem seu próprio contrato e testes; não basta
adicionar uma chamada Python e declarar concluído o perfil hosted.

## Fase 4 — referências, memória e efeitos de sistemas

`reference-pointer-slice` precede os usos de sistemas que dependem de memória
observável, lifetime, layout e unsafe.

- Completar referências e slices na CIR estruturada e na projeção humana.
- Integrar bounds, inicialização, aliasing, lifetime e escape ao modelo temporal.
- Congelar target/ABI e limites de unsafe para ponteiros e FFI.
- Definir atomics, volatile e MMIO por target, sem inferir autorização da sintaxe.

Aceite: negativos de use-after-release, aliasing, escape, alinhamento e faixa;
semântica de concorrência e efeitos explicitamente especificada; execução e
conformance independentes onde existem dois runtimes. Nenhuma implementação de
kernel ou firmware deve depender de contratos ainda não promovidos.

## Fase 5 — desenvolvimento estruturado por IA

Depende de um núcleo semântico estável. Um protótipo de índice pode ser feito antes,
mas não é a promoção da forma de patches da linguagem.

- Separar identidade estável do nó e hash de seu conteúdo/revisão.
- Definir patches locais tipados e pré-condições sobre o snapshot observado.
- Verificar tipos, referências, contratos e dependências antes da aplicação.
- Provar a projeção bidirecional IA/CIR/AILIG-G e os limites de preservação textual.
- Implementar reparo por diagnóstico com número finito de tentativas e evidência.
- Medir relevância, tokens e tempo contra o mesmo corpus em texto-fonte.

Aceite: aplicação real de patches; rejeição de IDs desconhecidos, snapshots
obsoletos, referências pendentes e mudanças fora do escopo; round-trip sem perda
semântica; corpus de reparo com falhas e abstenções; benchmark reproduzível. JSON
válido e hashes consistentes não demonstram correção do programa.

## Fase 6 — backends, distribuição e prontidão

Ordem arquitetural: interpretador de referência, backend portátil, native Linux,
freestanding ELF em QEMU e, depois dos gates pertinentes, experimentos de kernel.

- Produzir o backend portátil e um backend native Linux com equivalência medida.
- Publicar instalação suportada, pacotes versionados e checksums reproduzíveis.
- Verificar builds e execução sem depender da árvore de desenvolvimento original.
- Publicar referência, tutorial, API docs, exemplos e notas de migração.
- Tornar a suíte de conformidade consumível por terceiros.
- Para freestanding, verificar entrada, linker layout, startup e panic policy;
  exigir ELF que inicialize em QEMU e produza saída serial verificada.

Toolchains, linker, runtime portátil, ambiente Linux e QEMU são dependências reais
de validação. Ausência local dessas ferramentas deve constar como pendência ou ser
resolvida; não pode virar um skip aceito como prova de backend concluído.

## Validação e promoção de cada incremento

1. Especificação normativa e decisão de escopo antes de ampliar semântica.
2. Implementações, registries e schemas coerentes com o contrato.
3. Testes positivos, negativos e de concorrência pertinentes à alteração.
4. Paridade Python/Rust nos contratos com implementações duplas.
5. `python -m ailig.normative_matrix_0_1 --check`; regenerar a evidência somente
   quando o inventário/autoridades mudarem e revisar o resultado.
6. Preservar inventário congelado, binários de paridade pré-construídos, shards
   determinísticos e agregação completa. Não voltar ao gate monolítico.
7. Preservar o pin de Rust 1.99.0 até alteração explícita e testada.
8. Rodar as validações legadas exigidas por `CONTRIBUTING_AI.md` quando aplicável.
9. Atualizar handoff, estado, roadmap e changelog com resultados e limites reais.
10. Exigir os cinco workflows da promoção no mesmo commit: conformance,
    reproducible Rust build, structural canonical round-trip, structural
    differential fuzz e 10k differential fuzz.

Evidências internas e externas devem permanecer vinculadas ao repositório,
commit, execução, tentativa, shard e bytes do artefato. Resultado de um ancestral,
artifact ausente ou teste de paridade ignorado não aprova o novo incremento.

Uma fase só muda para concluída depois de cumprir seus aceites. A Developer Preview
permanece bloqueada enquanto houver P0 aberto. Os gates P1 de sistemas e IA têm
aceites adicionais; stable-1.0 exige revisão própria de compatibilidade, segurança
e ecossistema.

## Registro de continuação

Ao encerrar cada bloco, registrar:

- Commit de base e arquivos efetivamente alterados.
- Problema resolvido e comportamento verificável resultante.
- Comandos executados, ambiente e evidência de sucesso/falha.
- Gaps fechados por prova e gaps que permanecem abertos.
- Próximo passo concreto e dependências ainda indisponíveis.

Este plano preserva a prioridade escolhida pelo usuário. Ele não atribui datas de
conclusão sem medição e não autoriza substituir um aceite executável por uma
declaração de que a linguagem está completa.
