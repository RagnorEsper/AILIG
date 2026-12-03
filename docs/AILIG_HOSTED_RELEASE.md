# AILIG hosted release gate

Este documento define o gate reproduzivel do hosted vertical slice. Uma release nao e considerada promovivel porque uma unica patch release passou: cada combinacao obrigatoria de runner e linha de Python precisa produzir evidencia de sucesso, e o gate agregado precisa validar o conjunto completo.

## Comandos canonicos

Cada candidato executa, nesta ordem:

```text
python -m compileall -q parallel/experiments/hosted_vertical_slice
python parallel/experiments/hosted_vertical_slice/check_registry.py
python parallel/experiments/hosted_vertical_slice/run_tests.py
python cli.py build-run examples/hello.program.json
```

O ultimo comando roda com `parallel/experiments/hosted_vertical_slice` como diretorio de trabalho. O harness `release_gate.py` verifica que esta documentacao permanece sincronizada com esses comandos e que o README continua publicando o comando canonico de testes.

## Matriz e fallback

A matriz obrigatoria cobre Ubuntu 24.04 e Windows Server 2025 nas linhas Python 3.11, 3.12, 3.13 e 3.14. Para cada linha, o workflow tenta o patch primario promovido, depois um patch anterior e por ultimo o alias estavel daquela mesma linha. Uma tentativa pode falhar por indisponibilidade do toolcache ou regressao pontual; a linha so falha quando nenhum candidato conclui todos os comandos canonicos.

O fallback nao reduz o gate. Cada linha ainda e obrigatoria, e o job final exige uma evidencia valida para cada uma das oito combinacoes. Falha de instalacao, comando, schema, registry, suite ou CLI impede aquela tentativa de produzir evidencia.

## Evidencia por combinacao

Uma tentativa bem-sucedida grava um JSON canonico com:

- schema `ailig.hosted-release-evidence/0.1`;
- runner e linha de Python;
- patch release realmente executada;
- `registry_sha256` do snapshot publicado;
- lista exata dos comandos canonicos;
- resultado `success`;
- `evidence_sha256`, calculado sobre os demais campos em JSON canonico.

O workflow publica cada JSON como artifact. O release gate baixa os oito artifacts, rejeita campos extras, hash adulterado, versao fora da linha solicitada, combinacao duplicada, matriz incompleta ou divergencia de `registry_sha256` entre jobs.

## Checklist de promocao

1. Confirmar que as oito combinacoes produziram evidencia.
2. Confirmar que todas apontam para o mesmo `registry_sha256`.
3. Confirmar que o `Hosted release gate` terminou com `success`.
4. Conferir qual patch release foi realmente usada em cada linha; fallback e aceitavel, mas deve permanecer visivel na evidencia.
5. Se o primario falhar e um fallback passar, classificar a causa antes de promover novos pins: indisponibilidade de build/toolcache, regressao da patch ou regressao do codigo.
6. Para trocar um pin primario, validar primeiro a nova patch nos dois sistemas quando ela existir; nunca substituir os runners fixos por aliases `*-latest` no gate de release.
7. Nao promover se a documentacao canonica, registry check, suite completa ou CLI divergirem do harness.

## Diagnostico de falha

Sem artifact de evidencia para uma combinacao, consulte primeiro o job correspondente. Falha antes da execucao do harness indica infraestrutura/setup; falha dentro do harness identifica qual comando canonico retornou erro. Se um fallback concluir, a linha permanece compativel e o artifact registra a versao funcional. Se nenhum fallback concluir, o job e o release gate ficam vermelhos.
