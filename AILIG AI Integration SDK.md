# AILIG AI Integration SDK

**Proposta de projeto — 31/12/2026 — estado: planejado, não implementado integralmente**

Autor do projeto AILIG: Renato de Paula Moreira. Licença do projeto: Apache-2.0.

## 1. Motivação e origem

Em uma conversa apresentada pelo autor, Grok identificou a possibilidade de integrar experimentalmente o validador AILIG como ferramenta de IA, permitindo verificações e recibos reais em vez de apenas geração textual. A sugestão é uma hipótese técnica, não aprovação institucional da xAI, prova de execução ou evidência de consciência ou vontade própria do modelo.

O objetivo é permitir que Grok, ChatGPT, Claude, Gemini e modelos locais utilizem AILIG por interfaces interoperáveis, sem depender de uma parceria com qualquer fornecedor. A integração deve servir como plataforma de adoção e investigação científica, não substituir a missão da linguagem de sistemas.

## 2. Fundamentos e estado existente

AILIG prioriza representação canônica tipada (CIR), projeção humana AILIG-G, validação determinística, efeitos e capacidades explícitos, mudanças transacionais vinculadas ao hash da base e evidências estruturadas. O princípio é: a IA propõe; validadores determinísticos autorizam a forma executável. A autorização de efeitos externos permanece separada.

Reutilizar compiladores, interpretadores e validadores Python/Rust, CLI, API Rust incorporável, corpus diferencial, mecanismos de diagnóstico, recibos, store de artefatos e protocolos transacionais existentes. Não duplicar a semântica no SDK.

O aceite M8 é experimental e restrito à edição/auditoria de grafos puros em Linux x86-64; M9 cobre pacotes experimentais específicos Windows MSVC e Linux GNU x86-64. A distribuição pública permanece bloqueada pelos gates existentes; systems-effects e ai-graph-patch têm lacunas normativas. M10/M11 continuam reservados à autonomia da toolchain. Reprodução independente permanece pendente e obrigatória.

Referências: [Charter](ailig/spec/CHARTER.md), [toolchain](ailig/README.md), [estado](project_memory/CURRENT_STATE.md), [roadmap](project_memory/ROADMAP.md), [benchmarks](docs/benchmarks/README.md), [gates](ailig/spec/AILIG_DEVELOPER_PREVIEW_GATES.md).

## 3. Arquitetura proposta

```mermaid
flowchart TD
 A[Modelo de IA ou operador] --> B[SDK / MCP / API local]
 B --> C[Interface de agente e política de capacidades]
 C --> D[Validador determinístico AILIG]
 D -->|Inválido| E[Diagnóstico estruturado]
 D -->|Válido| F[Autorização de efeitos e executor isolado]
 F --> G[Recibos, testes e evidências]
 E --> A
 G --> A
```

| Componente | Responsabilidade |
|---|---|
| AILIG Core | Semântica e representações existentes |
| AILIG Validator | Validação determinística e conformidade |
| AILIG Runtime | Execução limitada aos perfis suportados |
| AILIG MCP Server | Descoberta e invocação padronizada de ferramentas |
| AILIG SDK | Clientes Rust e Python inicialmente; outras linguagens mediante demanda |
| AILIG Agent Interface | Consulta, projeção, proposta e manutenção estruturada |
| AILIG Evidence | Recibos, hashes, diagnósticos e trilhas de auditoria |
| AILIG AI Benchmark | Comparação reproduzível entre modelos e interfaces |

CLI e API Rust existentes são candidatos para o primeiro adaptador. MCP local via stdio é a primeira opção proposta; HTTP autenticado e serviço remoto são etapas posteriores condicionadas a revisão de segurança. Não presumir que um produto de chat permita instalar ferramentas arbitrárias; testar clientes e APIs que efetivamente suportem a interface.

## 4. Contrato inicial de ferramentas (proposto)

| Ferramenta | Entrada e comportamento |
|---|---|
| ailig_capabilities | Versão, perfis, operações suportadas e limites |
| ailig_inspect | Identidade do artefato e escopo; retorna projeção tipada |
| ailig_check | Fonte/artefato e perfil; valida sem executar |
| ailig_propose_patch | Hash da base, escopo e operações; gera candidato sem modificar original |
| ailig_validate_patch | Candidato, base e política; rejeita conflito, tipos e efeitos inválidos |
| ailig_test | Artefato validado, casos e orçamento; executor isolado |
| ailig_execute | Artefato validado e argumentos; autorização explícita quando necessária |
| ailig_commit_patch | Candidato validado, hash esperado e autorização do operador; publicação atômica |
| ailig_rollback | Identidade da transação e base atual; restauração somente de mudanças reversíveis |
| ailig_evidence | Consulta de recibos e resultados por identidade |

Os nomes são propostas, não comandos existentes. Ferramentas não suportadas devem retornar unsupported, nunca simular sucesso. Separar validação, autorização, execução e commit. Nenhum patch arbitrário de processo em execução é prometido.

Envelope versionado proposto: schema_version, request_id, operation, artifact_hash, base_hash, profile, scope, budget, status, diagnostics, evidence_refs. Respostas distinguem invalid, unsupported, conflict, denied, timeout, internal_error e success. Hashes e recibos normativos devem ser produzidos pelo núcleo, não inventados pelo adaptador. Idempotência para mutações, concorrência otimista e limites de tamanho/tempo. Dados externos e diagnósticos são dados não confiáveis, nunca instruções privilegiadas.

## 5. Segurança e recuperação

- Começar com leitura, validação e execução pura isolada; negar rede, shell, acesso arbitrário a arquivos e privilégios por padrão.
- Capacidades explícitas, menor privilégio, autorização externa ao modelo e revogação; não confundir validação semântica com permissão.
- Limitar CPU, memória, tempo, saída, profundidade e tamanho de entradas; cancelar e limpar processos.
- Confinar caminhos, rejeitar traversal e links que escapem do workspace; separar sessões e tenants.
- Validar schemas fail-closed; testar entradas malformadas, replay, concorrência, hashes obsoletos, prompt injection e exfiltração.
- Não registrar segredos; política de retenção e exportação de evidências; autenticação e TLS antes de exposição remota.
- Rollback transacional não desfaz efeitos físicos irreversíveis. Recuperação e diagnóstico básicos não dependem de IA.
- Preservar os gates de distribuição e não promover recursos experimentais sem evidência.

## 6. Roadmap paralelo AI-SDK

| Marco | Entrega e critério de aceite |
|---|---|
| SDK-0 | Inventário real de APIs e lacunas; ADR de integração; matriz de suporte e modelo de ameaças |
| SDK-1 | Adaptador local somente leitura/check; contratos versionados; paridade com CLI e validadores existentes; testes positivos/negativos |
| SDK-2 | SDK Rust/Python e servidor MCP stdio experimental; descoberta, diagnóstico e recibos reais; testes de integração com cliente independente |
| SDK-3 | Execução pura isolada com quotas e cancelamento; testes de abuso, isolamento e reprodução |
| SDK-4 | Consulta de grafos, propostas de patches, validação, commit e rollback apenas no escopo aceito; testes de conflito e recuperação |
| SDK-5 | Adaptadores para modelos e avaliação cega comparativa; publicar dados, scripts, versões e limitações |
| SDK-6 | Documentação bilíngue, exemplos, pacote experimental e guia de reprodução; release somente após gates aplicáveis e revisão de segurança |
| SDK-7 | Avaliar integração remota autenticada, escalabilidade e expansão de perfis conforme maturidade normativa |

Prioridade inicial: SDK-0 e SDK-1. Não bloquear a etapa 1B nem alterar M10/M11. Cada marco exige evidência registrada, revisão de regressões e atualização da memória do projeto. Sem prazo artificial nem alegação de conclusão sem execução dos testes.

Estrutura candidata (não criada): sdk/rust/, sdk/python/, integrations/mcp/, integrations/adapters/, tests/integration/, docs/sdk/, benchmarks/ai_sdk/. Confirmar organização real antes de implementar.

## 7. Protocolo científico

Hipóteses: ferramentas determinísticas podem reduzir erros e regressões; projeções seletivas podem reduzir contexto em certas tarefas; recibos podem melhorar auditabilidade; execução persistente isolada pode reduzir overhead. Todas são refutáveis.

Comparar modelos com fonte completa, fonte selecionada, CIR/projeção e SDK com ferramentas; controles equivalentes em Python, Rust e C quando aplicável. Fixar modelo, versão, parâmetros, tokenizer, orçamento, hardware, commit e corpus. Separar conjunto de desenvolvimento e conjunto reservado com hashes prévios. Incluir geração, reparo, manutenção cumulativa, migração entre módulos, especificação incompleta e falhas adversariais.

Métricas: correção na primeira tentativa e final, regressões, abstenções adequadas, tentativas, intervenção humana, tokens de entrada/saída/raciocínio quando disponíveis, custo por solução correta, tempo total e por etapa, CPU/RSS, chamadas de ferramentas, bytes transferidos, qualidade dos recibos e recuperação. Contagens locais não equivalem automaticamente a faturamento do provedor. Publicar amostras, dispersão e falhas; não selecionar apenas resultados favoráveis.

O piloto existente registrou 288 resultados coincidentes e 100 reversões com inverso conhecido. Esses números não comprovam vantagem do SDK, nem superioridade geral de desempenho. O roadmap registra ganhos e perdas de tokens conforme representação/tarefa. Preservar esses controles e medir o SDK separadamente. Reprodução por terceiros independentes é requisito obrigatório; respostas de modelos sem execução não substituem essa validação.

## 8. Adoção e apresentação externa

Preparar documentação em inglês, demonstração mínima reproduzível, exemplos de chamadas e recibos, matriz de capacidades e limitações, guia de instalação local e conjunto de desafios. Convidar pesquisadores da xAI e de outros fornecedores a avaliar a integração, sem atribuir endosso institucional. A disponibilização pública do código ou serviço deverá respeitar os gates de release. Não exigir acesso a repositórios privados nem expor credenciais.

## 9. Definição de sucesso

Um agente externo consegue descobrir capacidades, consultar e validar um programa, executar um teste puro autorizado, receber diagnóstico/recibo verificável, propor uma alteração suportada e demonstrar sua reversão em ambiente isolado. Um terceiro reproduz os resultados a partir de revisão fixada. Ganhos de eficiência são declarados apenas nas classes em que forem medidos sem perda de correção ou segurança.

A integração é uma frente complementar da AILIG, não uma promessa de consciência, autonomia irrestrita, autorreparo universal ou superioridade sobre outras linguagens.
