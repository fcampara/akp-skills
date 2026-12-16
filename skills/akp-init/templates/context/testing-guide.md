# Como testar <produto> em <ambiente de homologação>

Guia base para todo teste deste produto, de qualquer card. O QA lê antes de testar;
massa nova que funcionou ou parou de funcionar vai no histórico, com a data.
Fica em `testing.guides_dir` do profile; o mapa `testing.products` liga cada repo a este arquivo.

## Massa base (confirmada por <quem> em <AAAA-MM-DD>)

| # | Massa (rota, produto, conta pelo nome no cofre...) | Parâmetros | Uso sugerido |
|---|---|---|---|
| 1 | | | Caminho principal |
| 2 | | | Segunda opção / comparação |

### Como chegar no produto

- URL ou passo a passo de entrada, já com a massa 1.

## Como montar variações

| Caso | O que trocar |
|---|---|
| | |

## Regras

- Ambiente: só <homologação>. Ambientes proibidos: ver `policies.forbidden`.
- Até onde o teste vai (ex.: nunca finalizar pagamento real).
- Erros conhecidos do ambiente que são impedimento, não falha do card.
- Massas que não servem mais (com a data).

## Histórico

| Data | Massa | Resultado | Quem |
|---|---|---|---|
