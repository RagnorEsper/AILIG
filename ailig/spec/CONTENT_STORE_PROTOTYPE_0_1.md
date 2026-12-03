# Content Store Prototype 0.1

Status: bancada Python e Rust somente para diretorios temporarios/de teste.

## Layout

```text
root/
  objects/<sha256>.json
  generations/<bundle_sha256>.json
  refs/current
```

Objetos sao JSON canonicos imutaveis. Uma geracao referencia os hashes do modulo e do
source map; o manifesto fica armazenado sob o proprio `bundle_sha256`. `refs/current`
contem somente a identidade da geracao ativa.

## Publicacao

1. validar atomicamente o bundle completo em memoria;
2. gravar objetos ausentes em temporario, executar `fsync` e `os.replace`;
3. gravar o registro de geracao da mesma forma;
4. trocar `refs/current` por ultimo.

Uma interrupcao antes do passo 4 pode deixar objetos orfaos, mas nao publica estado
parcial. Em POSIX, o diretorio tambem recebe `fsync` depois do rename. No Windows, o
prototipo usa a atomicidade oferecida por `os.replace`.

A implementacao Rust usa `rename` seguido de sincronizacao do diretorio em POSIX. No
Windows, usa `MoveFileExW` com `REPLACE_EXISTING | WRITE_THROUGH`, preservando a troca
atomica tambem quando `current` ja existe.

## Leitura e rollback

Toda leitura recalcula o hash do objeto pelo nome, recompõe o bundle e chama o
verificador completo. Rollback primeiro carrega/verifica a geracao alvo e somente entao
troca `current`. Identidades aceitas sao exatamente 64 hexadecimais minusculos, evitando
que referencias sejam interpretadas como caminhos.

## Concorrencia

Python e Rust usam o mesmo `.publish.lock` consultivo. `publish` e `rollback` obtêm lock
exclusivo de processo; leituras permanecem livres e verificam hashes depois de abrir os
arquivos. O kernel libera o lock se o processo terminar. No Windows, `msvcrt.locking` e
`fs2` convergem no lock de byte do sistema; em POSIX, ambos usam `flock`.

O teste cruzado mantem o lock em Python, espera Rust sinalizar que chegou ao ponto de
publicacao, comprova que ele nao termina e somente entao libera o escritor.

## Recuperacao conservadora

`recover` opera sob o lock de escritor e primeiro audita todas as geracoes. Todo objeto
referenciado por qualquer geracao e preservado, mantendo o historico de rollback. Apenas
temporarios com nome iniciado por `.` dentro das tres areas conhecidas e objetos com nome
SHA-256 valido, conteudo verificavel e sem referencia sao candidatos a remocao.

O plano completo e calculado antes da primeira exclusao. Geracao invalida, hash de objeto
incorreto ou nome JSON inesperado aborta sem remover nada. Teste cruzado cria duas geracoes
e um orfao em Python, executa `recover` em Rust e revalida o historico em Python.

`audit` expoe o mesmo plano sem excluir. O recibo
`ailig.store-recovery-plan/0.1` ordena identidades e caminhos, lista geracoes preservadas,
temporarios e objetos orfaos, e inclui `plan_sha256` calculado sobre os demais campos.
Python e Rust produzem recibos estruturalmente identicos e o mesmo hash no mesmo store.

Antes da primeira escrita, `publish` canonicaliza os tres objetos e aplica limites de
16 MiB por objeto e 32 MiB por transacao por padrao. Python aceita limites explicitos no
construtor e Rust em `with_limits`; zero e invalido. Esses limites protegem a bancada,
mas ainda nao constituem quota persistente ou contabilidade por usuario.

`account` audita o store, mede arquivos `.json` de objetos e geracoes, vincula `current`
e persiste atomicamente `refs/usage.json`. O recibo `ailig.store-usage/0.1` inclui
contagens, bytes e `usage_sha256`; Python e Rust produzem valores identicos. `usage`
revalida o snapshot persistido. Ele nao e atualizado implicitamente e pode ficar antigo
apos mutacoes, logo ainda nao deve ser usado como quota em tempo real.

O campo `state_sha256` identifica um inventario ordenado de `{sha256, bytes}` para cada
objeto e geracao, mais `current`. Python/Rust calculam a mesma raiz. `usage_is_fresh` nas
duas implementacoes remede sem persistir e exige igualdade integral; adicionar uma
geracao torna o snapshot antigo sem sobrescrever o recibo armazenado.

## Politica de atualizacao 0.1

A politica e manual e fail-closed. Somente `account()` cria ou renova o snapshot;
`publish`, `rollback` e `recover` nunca o atualizam implicitamente. Assim uma mutacao ja
confirmada nao retorna falha tardia por um erro secundario de contabilidade.
`require_fresh_usage()` e o gate para futura quota/retencao: recusa snapshot ausente ou
antigo e retorna o recibo somente após igualdade integral com nova medicao.

`evaluate_quota` e somente avaliacao: exige snapshot fresco, compara limites nao
negativos de geracoes, objetos e bytes totais e retorna
`ailig.store-quota-evaluation/0.1` com observados, violacoes ordenadas, hash do snapshot e
`evaluation_sha256`. Python/Rust geram recibo identico. Nenhuma publicacao e bloqueada e
nenhum arquivo e removido. Schema, `ArtifactKind`, validadores independentes e corpus
positivo/negativo recompõem estrutura, decisão e hash antes de aceitar o recibo.

Escopos 0.1: `store` mede todo o historico; `current` mede somente a geracao ativa, seu
registro e os tres objetos vinculados. Store vazio produz zeros em `current`. Ambos usam
o snapshot global fresco como evidencia e continuam estritamente nao destrutivos.

Namespaces persistem em `refs/namespaces.json` como mapa canônico ordenado de nome AILIG
para geracao verificada. Nomes nao podem conter caminhos; binding exige `load` integral.
Python/Rust editam o mesmo registro e ele participa de `state_sha256`. Nesta fase sao
aliases, nao propriedade, isolamento, autorizacao nem escopo de quota.

## Limites

- nao e um sistema de arquivos e nao deve receber particao real;
- o lock e consultivo; processos que deliberadamente o ignoram nao sao bloqueados;
- arquivos desconhecidos fora dos padroes reconhecidos sao preservados, nao interpretados;
- ainda nao ha politica de retencao, quota persistente ou contabilidade por identidade;
- durabilidade Windows precisa de testes de falha de energia especificos;
- interoperabilidade Python/Rust no mesmo diretorio e testada nos dois sentidos: Rust
  carrega a geracao Python; Rust publica outra; Python e Rust recarregam o mesmo bundle;
- simulacao deterministica Rust cobre interrupcao depois de cada objeto, geracao e
  ponteiro: o estado observavel e sempre a geracao antiga ou a nova integralmente valida.
