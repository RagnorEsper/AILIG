# Planejamento

O [roadmap canônico](../AILIG_RESEARCH_AND_ROADMAP.md) define M0–M11 e os
critérios de saída. Consulte o [estado atual](CURRENT_STATE.md) e os
[critérios do Developer Preview](../ailig/spec/AILIG_DEVELOPER_PREVIEW_GATES.md)
antes de propor uma promoção.

Após a distribuição estável do M9, o M10 exige recompilação reproduzível do compilador em AILIG. O M11 exige ferramentas próprias e compilação cruzada.

M5 concluído no escopo experimental do [aceite](../docs/AILIG_M5_ACCEPTANCE.json). M6 concluído no ambiente de laboratório x86-64. [M7 aceito no Flow 0.5](../docs/AILIG_M7_ACCEPTANCE.json).

## Sequência de entrega

1. [M8 aceito no escopo experimental](../docs/AILIG_M8_ACCEPTANCE.json) para grafos puros em Linux x86-64.
2. [M9 aceito no escopo técnico experimental](../docs/AILIG_M9_ACCEPTANCE.json) em a50f52f. Assinatura e revisão de redistribuição pendentes para publicação.
3. [Revisão M0–M9](../docs/AILIG_M0_M9_REVIEW.md) aprovada pela CI em `315ee5f`.
4. [Piloto comparativo](../docs/benchmarks/README.md) executado em Linux x86-64. [Ensaio inicial em uma sessão](../docs/novel/README.md) executado. Ampliar as cargas, separar os custos por etapa e avaliar o conjunto de 300 solicitações em sessões independentes com telemetria de uso.
5. Otimizar com base nos dados e repetir os testes comparativos.
6. Validar segurança e compatibilidade antes de liberar a versão 1.0.

Testes funcionais, conformidade e regressão continuam durante o desenvolvimento.
Os pilotos de avaliação permanecem como histórico. O adiamento da comparação
não promove marcos nem altera a matriz normativa. M10 e M11 preservam a
trilha de autonomia definida no roadmap canônico.

## Histórico de trabalho do M9

Registro das etapas anteriores ao aceite. Validar [dependências e proveniência por alvo](../docs/AILIG_M9_INDEPENDENCE.md) em instalações limpas.

M9 — Conferir os artefatos ailig-audit de Linux GNU e Windows MSVC antes do aceite. Windows GNU segue sem validação.

M9 — Relatórios de 54b924ad conferidos. Restam instalação sem Rust no disco, recursos, conformidade e proveniência de release.

M9 — Expandir as medições com cargas complexas e comparar revisões em ambiente controlado.

M9 — Execução offline Linux validada. Priorizar conformidade distribuída, proveniência e avaliação de variação entre repetições.

M9 — Estender verificação instalada aos demais perfis após conferir os inteiros no Windows MSVC.

M9 — Conferir os relatórios ailig-installed de 251 transações. Ampliar cobertura de memória, concorrência e efeitos.

M9 — Após a validação remota da suíte de memória, ampliar conformidade de efeitos e ABI e revisar proveniência.

M9 — Revisar a cobertura de ABI de agregados e a proveniência de distribuição após validar os relatórios de efeitos.

M9 — A referência de agregados é independente da geração escalar. Manter essa distinção na matriz de suporte e revisar a proveniência dos pacotes.

M9 — Geração inicial de registros implementada. Permanecem agregados aninhados e chamadas entre funções fora do recorte. Revisar proveniência da distribuição.

M9 — Registros aninhados implementados para uma função sem efeitos. Permanecem chamadas entre funções e proveniência de distribuição.

M9 — Chamadas locais lineares implementadas. Permanecem fora do recorte chamadas entre módulos com agregados. Revisar proveniência da distribuição.

M9 — Conferência conjunta implementada. Revisar componentes do runtime, identidade do publicador e assinatura antes de promover uma distribuição.

M9 — Verificador offline em `ailig.packaging.signature`. Linux e Windows testados com chave Ed25519 temporária sobre o candidato a7c0a00. Pendentes a assinatura oficial e a revisão do runtime.

M9 — Candidato d47975f conferido com os artefatos da execução 50179827293. A coleta agora compara as importações de dez executáveis com as referências em docs/m9. Revisão dos componentes estáticos e transitivos pendente.

M9 — Coleta de closure.json nos dois hosts de CI. O candidato exige o grafo transitivo das importações ordinárias de cada pacote. Componentes estáticos e cargas opcionais têm escopo separado.

M9 — Revisão transitiva de carregamento concluída nos dez executáveis da revisão 82a57f9. Evidências em docs/m9/82a57f9. A CI dos pacotes passou e o candidato foi reproduzido. Restam componentes estáticos, cargas opcionais e assinatura oficial.

M9 — Mapas de vinculação, avisos do Rust e rastreamento de cargas por executável em runtime.json. A assinatura oficial segue reservada para distribuição.

M9 — A coleta identifica os arquivos estáticos por origem, versão e hash e registra caminhos relativos das bibliotecas carregadas nos testes.

M9 — Revisão técnica dos componentes estáticos e cargas observadas concluída para os dez executáveis de 5ed4010. Evidências em docs/m9/5ed4010. Oito jobs dos pacotes aprovados. Assinatura e revisão de redistribuição ficam para a preparação pública.

M9 — verify-installed compara a instalação com o ZIP fixado antes e depois da execução isolada. Guia de migração e matriz de suporte em docs/AILIG_M9_INDEPENDENCE.md.

M9 — Atualização e reversão Linux até a50f52f verificadas com duas origens e quatro projetos. Evidências e controle de recursos em docs/m9/a50f52f. CI 50197249171 aprovada em Linux e Windows, com 24 execuções por alvo entre CLIs distintas.

M9 — Migração 0.2 cobre reabertura após edição e renovação do selo, detecção de regressões e rejeição de artefatos e argumentos inválidos.

M9 — CI de transferência de artefatos estruturados entre Linux e Windows, com 16 execuções por sentido e validação prévia dos hashes.

M9 — O fluxo de portabilidade compara respostas completas nos dois sentidos, incluindo falhas de argumentos e hashes de execução. A comparação exige dois destinos distintos e 16 artefatos por destino.

M9 — Relatórios Linux e Windows da execução 50198741765 arquivados. Conferência offline com python -m tools.m9.evidence e comparação da CI com a referência de 64 respostas.

M9 — Avaliador tools/m9/installed.py e jobs external para repetir a suíte distribuída sem checkout nos dois sistemas.
