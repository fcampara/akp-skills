# Google Tag Manager e Google Analytics (GA4)

Coleta de eventos de produto: o app faz `dataLayer.push`, o GTM transforma em tag e o GA guarda, gera relatório e alerta. No fluxo AKP, o time costuma ser dono só da primeira parte (o evento no `dataLayer`); tags, relatórios e alertas podem ser de outra área.

## Quem usa

| Papel | Para quê |
|---|---|
| refinamento (ou `owner`) | escreve o contrato do evento (nome, campos, valores) e separa o que é do time do que é do `holder` |
| dev-frontend | implementa o `dataLayer.push` conforme o contrato |
| qa | valida o evento no navegador (dataLayer e request de coleta) |
| bug-hunter | confirma se o evento saiu do app quando alguém diz que "não chegou no GA" |

## Acesso

`tools_config.google-analytics.access`:

| Valor | O que o papel faz |
|---|---|
| `none` | o time não entra no GTM nem no GA. A entrega termina no evento no `dataLayer` e no request de coleta, vistos no navegador (`evidence`). Tag nova, relatório, dashboard e alerta viram aviso ao `holder`, nunca card do time nem item de aceite. |
| `read` | lê relatórios e debug view para confirmar a chegada. |
| `write` | como `read`, mais tags e configurações, com ok humano. |

## Aviso ao holder (sem acesso)

Um bloco só: evento e campos que mudam, valores novos ou removidos, a partir de quando (deploy/GMUD) e o que pode quebrar (filtro, relatório, alerta que conta por valor antigo).

## Travas

- Sem acesso: não escrever critério de aceite que dependa do GA; não prometer dashboard.
- Teste só no ambiente de teste, sem dado real de cliente.

## Campos do contexto (`tools_config.google-analytics`)

| Campo | O que é |
|---|---|
| `access` | `none`, `read` ou `write` |
| `owner` | papel que responde pelo contrato de evento |
| `holder` | quem tem o acesso de fato |
| `evidence` | o que dá para observar sem acesso |
| `containers` | ids públicos de container e propriedade |
