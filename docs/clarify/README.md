# Quando pedir esclarecimentos

O objetivo é localizar a instrução exata a alterar na [revisão 100](../fused/README.md).
Cada exemplo contém três entradas u64 e uma saída. O avaliador enumera
os 100 códigos compatíveis com os exemplos e com o módulo informado, se houver.

Com entradas nulas restam várias possibilidades. O avaliador pede a saída
para a tripla PROBE de tools/clarify/trial.py. Essa tripla produz 92
resultados distintos, dos quais 84 identificam um único código. Nos oito
pares restantes as operações atuam bit a bit. As oito combinações de três
bits cobrem a tabela verdade de cada par. Como as tabelas coincidem,
nenhum novo exemplo distingue os dois códigos. É necessário pedir o módulo
quando a tarefa exige a identidade da instrução.

O [relatório](report.json) registra 100 pedidos de saída, oito pedidos de
módulo, 100 identificações e 100 conflitos. São decisões intermediárias
com entradas repetidas, sem independência estatística. Os conflitos combinam
um módulo conhecido, a saída da tripla e uma saída invertida para zeros.
Os 328 casos por executor incluem 200 verificações das duas triplas e
128 linhas das tabelas verdade dos pares, incluindo repetições.

Execute os comandos da raiz após compilar o binário release como no
[fluxo de CI](../../.github/workflows/ailig-fused-maintenance.yml).

```sh
python -m unittest tools.clarify.test_trial
python -m tools.clarify.trial
```

Este controle de desenvolvimento usa um avaliador determinístico em Python.
A execução das instruções AILIG é comparada em Python e Rust. Uma avaliação
de modelos requer tarefas separadas e compromisso anterior às respostas.
