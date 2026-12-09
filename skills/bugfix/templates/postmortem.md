# Post-mortem — <projeto>

- Projeto: `<slug>`
- Data: `YYYY-MM-DD HH:mm` (America/Sao_Paulo)
- Repo alvo: `<path ou remote>`
- Classificação: confirmada | provável | inconclusiva | mitigação

## Sintoma

O que o utilizador / sistema via. Sem PII, tokens ou secrets.

## Causa raiz

O que estava errado e **porquê**. Hipótese não vai aqui — só o que a evidência fechou.
Se inconclusivo: o que faltou para fechar.

## Correções

O que mudou no comportamento (não lista de ficheiros). Separar:

- correção definitiva
- mitigação (se houver)
- observabilidade (se houver)

## TDD

- Teste RED: `path` — o que falhava
- GREEN: o mínimo que passou
- Skip IaC: justificado / não

## O que não fizemos

Risco residual, débito, follow-up.

## Lição

Uma frase que um agente deve lembrar na próxima ocorrência neste projeto.
