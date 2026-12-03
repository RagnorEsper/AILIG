# ADR-0003: bootstrap em JSON e Python sem dependencias

Status: aceita em 2026-07-18.

## Contexto

AILIG precisa de uma primeira especificacao executavel antes de possuir parser,
toolchain ou runtime proprios. Adotar cedo um formato binario ou depender de grande
framework dificultaria revisar a semantica inicial e criaria dependencia circular.

## Decisao

Usar JSON UTF-8 estrito como representacao de intercambio 0.1, canonicalizado por
ordem de chaves e separadores fixos, e um validador Python sem bibliotecas externas.
JSON Schema documenta a fronteira. Essa representacao nao e promessa de ABI nem o
formato binario final.

## Consequencias

- corpus e diagnosticos podem ser lidos e revisados imediatamente;
- o bootstrap funciona no Windows e no Linux atuais do CDBOS;
- numeros em ponto flutuante ficam proibidos ate haver semantica numerica explicita;
- desempenho e compactacao nao sao objetivos desta etapa;
- uma implementacao Rust e outra independente devem substituir a confianca no
  validador Python antes de runtime privilegiado ou kernel.
