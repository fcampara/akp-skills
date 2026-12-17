# Cloudflare (CDN, WAF e borda)

Borda HTTP na frente das aplicações: cache, WAF, bot management, rate limit, páginas de erro 52x e reescrita de resposta. No fluxo AKP, entra para explicar um comportamento que não vem do app (bloqueio, 403/429 da borda, body de 502/504 trocado) e para ler as regras antes de uma GMUD que dependa delas.

## Quem usa

| Papel | Para quê |
|---|---|
| devops (ou `owner`) | dono: investiga a borda, lê regras (com acesso) ou monta o pedido ao `holder` (sem acesso) |
| bug-hunter | separa erro da borda de erro do app, com a evidência que chega ao cliente |
| release | confere se a GMUD depende de regra de borda e se ela foi validada |

## Acesso

`tools_config.cloudflare.access`:

| Valor | O que o papel faz |
|---|---|
| `none` | a ferramenta é conhecida, mas o time não entra. Só evidência externa (`evidence`): header `cf-ray`, `server: cloudflare`, página de desafio, status 520-527. Mudança ou leitura de regra vira pedido ao `holder`. |
| `read` | lê zonas, regras e eventos de firewall pela API com o token do cofre. |
| `write` | como `read`, mais escrita, sempre com plano e ok humano (produção com ok explícito). |

## Pedido ao holder (sem acesso)

Um bloco só, pronto para colar:
- o que se viu (URL, horário UTC, status, `cf-ray`);
- a hipótese (regra, cache, limite);
- a pergunta objetiva (ler a regra X, liberar Y, confirmar Z);
- o impacto no card e o prazo (ex.: antes da GMUD).

## Travas

- Sem acesso: nunca tentar entrar, nunca pedir credencial no chat.
- Nunca desligar proteção para destravar teste.
- Produção: só com ok humano explícito.

## Campos do contexto (`tools_config.cloudflare`)

| Campo | O que é |
|---|---|
| `access` | `none`, `read` ou `write` |
| `owner` | papel que responde pela ferramenta |
| `holder` | quem tem o acesso de fato |
| `zones` | zonas e domínios relevantes |
| `evidence` | o que dá para observar sem acesso |
