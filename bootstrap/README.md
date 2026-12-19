# Reconhecimento incremental de lexemas

[lexeme.ailig](lexeme.ailig) implementa em AILIG-G 0.3 as regras
`IDENTIFIER` e `INTEGER_LITERAL` do [parser](../ailig/g_bounded_parser_0_3.py).
É um componente experimental para o M10. O compilador atual continua em uso.

O chamador delimita um único lexema e começa com estado 0. Passe a
`main(count,state,word)` de um a oito bytes por chamada, primeiro byte nos
oito bits menos significativos. Reutilize o retorno como estado. Pare ao
primeiro erro. Para encerrar, passe contagem zero uma vez.

| Retorno | Significado |
|---|---|
| 1–96 | Identificador válido com esse comprimento |
| 97 | Sinal negativo aguardando dígito |
| 98 | Inteiro decimal válido sintaticamente |
| 99 | Byte incompatível com o lexema |
| 100 | Identificador acima de 96 bytes |
| 101 | Estado ou contagem inválidos |
| 102 | Lexema vazio |
| 103 | Sinal sem dígitos |

O grafo acíclico contém oito passos que compartilham a função de transição.
A representação aceita fragmentos de tamanho variável e ignora os bits fora
da contagem. O reconhecimento de inteiros não converte o valor nem verifica
a faixa do tipo. A separação dos lexemas no fonte ainda cabe ao chamador.

Para verificar, compile o binário de referência e execute os testes na raiz.

```sh
cargo build --release --locked --manifest-path ailig/validator-rs/Cargo.toml --target-dir ailig/validator-rs/target --bin ailig
python -m unittest tools.bootstrap.test_lexeme
```

## Fluxo de bytes do perfil estruturado

A entrada `scan(byte,position,state)` separa lexemas de assinaturas e corpos
de funções. Comece na posição zero com estado 120 para o cabeçalho ou zero para um fragmento. Passe um byte por vez e use
256 para fim do fluxo. A posição é um deslocamento absoluto em bytes de
até 48 bits, fornecido pelo chamador.

O resultado contém posição nos 48 bits superiores, evento nos oito seguintes
e estado nos oito inferiores. O estado 104 guarda um zero isolado. O código
105 rejeita continuação desse zero ou zero após sinal negativo, conforme a
forma decimal canônica do parser estruturado. Os erros 99, 100 e 103
apontam para o byte que revelou a falha, inclusive o fim do fluxo. Argumento
fora do domínio retorna 101 sem posição. Pare em qualquer erro.

| Evento | Ação do chamador |
|---|---|
| 0 | Consuma o byte. Estado zero indica espaço, tabulação, CR ou LF |
| 1 | Emita identificador e reapresente o delimitador com estado zero |
| 2 | Emita inteiro e reapresente o delimitador com estado zero |
| 3 | Emita e consuma pontuação simples de `(),:<=>` |
| 4 | Emita a seta e consuma o segundo byte |
| 5 | Encerre o fluxo |
| 6 | Emita o literal incluindo as aspas e consuma a aspa final |
| 7 | Emita o cabeçalho e reapresente CR, LF ou fim do fluxo com estado zero |

Os estados 120 a 129 reconhecem a linha canônica `ailig 0.3`. O código 108
indica o primeiro byte divergente ou a posição de truncamento. O chamador
deve normalizar espaços externos antes de iniciar se aceitar outras formas.

Os estados 110 a 115 processam texto, escapes JSON simples e quatro dígitos
hexadecimais após um escape Unicode. O erro 106 indica controle bruto ou
fim prematuro. O erro 107 indica escape inválido. Os bytes são preservados.
A validação de UTF-8, escalares Unicode, tamanho e conteúdo hexadecimal de
`bytes` permanece a cargo das etapas seguintes.


Palavras reservadas e os prefixos `char` e `bytes` são identificadores.
A verificação de tipos e a gramática ficam para o parser.
O chamador de referência está em [test_scan.py](../tools/bootstrap/test_scan.py).
Execute `python -m unittest tools.bootstrap.test_scan` após a compilação.
