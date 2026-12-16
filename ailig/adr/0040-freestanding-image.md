# 0040 · Inicialização e fronteira do ambiente de teste

A [imagem M6](../spec/AILIG_M6_IMAGE_0_1.md) separa o artefato freestanding
do processo Linux que fornece memória e observa o trap. A ABI fixa usa
duas regiões com permissões distintas e uma pilha da própria imagem.
Reutilizamos a fonte atômica M5 e duas funções do catálogo de plataforma.
Isso permite observar o resultado da entrada compilada sem inserir um
adaptador de saída Linux no artefato. O teste depende de Linux x86-64 e
do compilador C local. A imagem depende apenas do contrato de carga.
