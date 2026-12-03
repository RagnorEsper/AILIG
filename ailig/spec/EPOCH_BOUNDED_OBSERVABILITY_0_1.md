# Observabilidade delimitada por epocas - direcao 0.1

Status: requisito arquitetural; ainda sem schema executavel.

## Objetivo

Impedir que eventos brutos de kernel, rede, armazenamento e processos saturem filas ou
o contexto da IA. Agregadores deterministas fecham janelas explicitamente identificadas
e entregam snapshots compactos, verificaveis e causalmente ligados aos eventos de origem.

## Artefatos futuros

- `observation-event`: evento bruto limitado, tipado e com origem;
- `observation-epoch`: limites monotônicos, fontes e politica de agregacao;
- `observation-summary`: contagens, extremos, deltas, alertas e hashes de segmentos;
- `health-snapshot`: projecao pequena destinada ao planejador cognitivo.

Epocas usam identificadores e relógio monotônico do boot/sessao, nao apenas horario civil.
O resumo registra eventos perdidos, truncamento, capacidade da fila e versao do agregador.
Ausencia de eventos nunca equivale automaticamente a saude.

## Invariantes

- Eventos brutos permanecem fora do prompt por padrao.
- Todo resumo declara cobertura, perda e politica de agregacao.
- Alertas vitais atravessam canal reservado e nao aguardam fechamento de lote.
- A IA pode solicitar detalhe por hash, sem receber implicitamente todo o historico.
- Resumo e evidencia; nao e autorizacao nem prova absoluta de saude.
