# Contribuindo para a AILIG

As [diretrizes de contribuição](ailig/CONTRIBUTING.md) explicam como propor mudanças e documentar proveniência.

## Fluxo de trabalho

- Use `main` como única branch permanente de desenvolvimento.
- Parta de `main` atualizada. Para uma mudança maior, crie uma branch temporária e abra o PR diretamente para `main`.
- Confira os testes do SHA candidato. Integre preservando a ancestralidade dos commits.
- Após o merge, execute `git fetch origin --prune` e confira `git merge-base --is-ancestor origin/<branch> origin/main`. Se o resultado for zero e nenhum PR aberto depender da branch, remova a referência temporária. Preserve históricos exclusivos até revisá-los.

## Documentação

Atualize o [estado](project_memory/CURRENT_STATE.md) e a [retomada](project_memory/RECOVERY_PROMPT.md) substituindo instruções antigas. Registre resultados por revisão no [histórico](project_memory/PHASE_HISTORY.md). Guarde decisões de arquitetura nos ADRs e critérios de aceite no [roadmap](AILIG_RESEARCH_AND_ROADMAP.md). Evite copiar o mesmo diário para cada índice.
