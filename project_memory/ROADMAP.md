# Planejamento

O [roadmap canônico](../AILIG_RESEARCH_AND_ROADMAP.md) define M0–M11 e os
critérios de saída. Consulte o [estado atual](CURRENT_STATE.md) e os
[critérios do Developer Preview](../ailig/spec/AILIG_DEVELOPER_PREVIEW_GATES.md)
antes de propor uma promoção.

Após a distribuição estável do M9, o M10 exige recompilação reproduzível do compilador em AILIG. O M11 exige ferramentas próprias e compilação cruzada.

M5 concluído no escopo experimental do [aceite](../docs/AILIG_M5_ACCEPTANCE.json). M6 concluído no ambiente de laboratório x86-64. [M7 aceito no Flow 0.5](../docs/AILIG_M7_ACCEPTANCE.json).

M8 em andamento. A edição de operação preserva a [estrutura compilada](../ailig/adr/0047-local-edit-structure.md). Priorizar transações de patch em grafos, preservação de identidade e testes comportamentais. A distribuição continua bloqueada.

M8 iniciou transações de terminadores. Em seguida, validar dependências entre interfaces e preservar identidade em renomeações.

O [reparo de fluxo](../docs/AILIG_M8_CFG.md) cobre exemplos por módulo. Faltam dependências entre interfaces e avaliação com modelos.

M8 · Dependências diretas e transitivas cobertas em Python. Ligação também disponível em Rust. Transações vinculadas disponíveis em ambas as implementações.

M8 — Renomeação privada em Python e Rust com paridade testada em chamadas diretas e tabelas fechadas.

M8 parcial — Replay e reversão em memória de até 16 renomeações em lote disponíveis em Python e Rust.

M8 — Seleção, abstenção e verificação de reparos por exemplos em Python e Rust para módulos independentes.

M8 — Reparo vinculado em Python e Rust com exemplos obrigatórios do consumidor e das folhas e verificação do relatório.

M8 — Transferência de grupos privados entre módulos e verificação de recibos em Python e Rust.

M8 — Edição e verificação de exportações em Python e Rust para módulos independentes. Integração com consumidores diretos e transitivos implementada.

M8 — Avaliação de cinco tarefas com candidatos fixos, controles de regressão e evidência reproduzível. Medição com modelos e tokenizadores ainda pendente.

M8 — Classificador local com BPE avaliado em 18 instruções. Verificação reproduzida no pacote Linux x86-64. Avaliação com LLM pendente.
