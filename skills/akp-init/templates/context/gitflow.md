# Gitflow: <repo>

Fonte: <quem definiu ou "akp-analyse"> em <AAAA-MM-DD>. Lido pelo release, tech-lead, devs e reviewer.
Montado ou validado pelo akp-analyse (passo 4d); o que o repo não prova vem do humano.

## Branches de ambiente

| Branch | Ambiente | Recebe como |
|---|---|---|
| `<default>` | | MR da branch de trabalho |

## Branch de trabalho

`feat/{key}-{slug}` ou `fix/{key}-{slug}` a partir de `origin/<base>`. MR para `<base>`.

## Promoção entre ambientes

| De → Para | Como (MR inteiro, cherry-pick `-x`, pipeline) | Quem decide | Gatilho |
|---|---|---|---|
| <integração> → <homologação> | | automático (release) ou humano | ex.: card no ar e verde na integração |

- "automático": o release promove sozinho e avisa. "humano": o release pede ok antes, com o recorte.
- Sem linha aqui para uma promoção: o release pergunta ao humano e grava a resposta neste arquivo.

## Produção

- Como chega (MR para `main`, branch `release/...`, GMUD) e quem aprova.

## Exceções

- 
