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
