# Contribuindo para a AILIG

As [diretrizes de contribuição](ailig/CONTRIBUTING.md) explicam como propor mudanças e documentar proveniência.

## Fluxo de trabalho

- Use `main` para revisões integradas e `develop` para o trabalho em curso.
- Crie branches curtas a partir de `develop` e direcione os PRs para ela. Evite encadear PRs com bases temporárias.
- Para promover `develop` a `main`, confira o CI do SHA atual e preserve a ancestralidade. Atualize `develop` após a integração.
- Antes de apagar uma branch, atualize as referências e verifique se a ponta está contida no destino com `git merge-base --is-ancestor origin/<branch> origin/develop`. Confirme que nenhum PR aberto depende dela. Preserve branches com commits exclusivos até revisar o conteúdo e o histórico.

## Documentação

Atualize o [estado](project_memory/CURRENT_STATE.md) e a [retomada](project_memory/RECOVERY_PROMPT.md) substituindo instruções antigas. Registre resultados por revisão no [histórico](project_memory/PHASE_HISTORY.md). Guarde decisões de arquitetura nos ADRs e critérios de aceite no [roadmap](AILIG_RESEARCH_AND_ROADMAP.md). Evite copiar o mesmo diário para cada índice.
