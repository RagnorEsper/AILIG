# AILIG Rust Embedding API 0.1

Status: bootstrap experimental, superficie minima versionada.

Identificador da API: `ailig.rust-api/0.1`.

## Objetivo

Permitir que runtime, ferramentas, testes e futuramente componentes CDBOS usem o
nucleo AILIG em processo, sem analisar a saida da CLI ou iniciar subprocessos.

## Superficie publica

- `compile_g(source, source_name)`: AILIG-G minima para AILIG-CIR validada.
- `validate_artifact(kind, artifact)`: valida artefatos AILIG fechados e retorna
  `ValidationReceipt` com tipo e SHA-256 canonico.
- `execute_pure(module, entrypoint)`: executa somente o perfil puro e retorna
  `ExecutionReceipt` com o documento `ailig.execution/0.1`.
- `ApiError`: erro tipado com versao da API, fase estavel e mensagem descritiva.

`ArtifactKind` e fechado em `Module`, `Patch`, `Evidence`, `SourceMap`,
`BundleManifest`, `StoreRecoveryPlan`, `StoreUsage`, `StoreQuotaEvaluation` e
`NamespacePolicy`, `Principal`, `PrincipalProof`, `PrincipalAcceptance` e
`AuthorizationDecision`; strings arbitrarias nao fazem parte da API
`AuthorizationTicket` e `AuthorizationRecord` completam a cadeia journal-before-ticket.
incorporavel. A CLI pode continuar oferecendo operacoes auxiliares.

## Compatibilidade

O identificador da API Rust e independente das versoes dos schemas CIR. Durante 0.1,
novos itens podem ser adicionados, mas significado ou tipo dos campos existentes nao
deve mudar sem nova versao. Documentos JSON continuam sendo a fronteira canonica; os
tipos Rust sao recibos e controles de chamada, nao uma segunda representacao da CIR.

O teste de contrato `api_contract_0_1.rs` fixa o identificador da API, um hash canonico
de referencia, campos essenciais de `ailig.execution/0.1`, suporte aos tipos
`ArtifactKind` e as fases `validation`/`pure-execution`. Mudanca intencional nesses
invariantes exige nova versao ou atualizacao explicitamente revisada do contrato.

## Limites atuais

- API experimental, ainda sem garantia SemVer de crate publicado.
- Execucao publica limitada ao perfil puro e sem efeitos.
- Mensagens humanas de `ApiError` nao sao identificadores estaveis; consumidores devem
  decidir pela fase e pelo sucesso/erro.
- Parser AILIG-G reside em `g_parser.rs`, interpretador puro em `pure_executor.rs` e
  validacao/canonicalizacao em `validator.rs`. Auxiliares compartilhados usam somente
  visibilidade interna ao crate; a superficie publica continua limitada a esta API.
- Coordenacao de argumentos, arquivos e batch reside em `cli.rs` e nao faz parte da API
  incorporavel, embora `run()` permaneça reexportado para o binario fino.
