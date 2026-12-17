<!--
Modelo de guia de stack (akp). Uma página no máximo.
Só decisões do local que valem para a família inteira. Nada de tutorial do framework
(o modelo já sabe; API e versão vêm do Context7). O que é de um repo só fica no CLAUDE.md/AGENTS.md dele.
Ligado no profile em `stacks.<familia>` (guide + repos). Dono atualiza depois do merge que muda uma decisão.
-->
# Stack: <familia>

Repos: <lista ou glob>. Atualizado em <data> por <papel> (card <KEY>).

## Versões
| Lib | Versão alvo | Observação |
|---|---|---|
| <framework> | <x.y> | |

## Decisões
Uma linha por decisão: **regra** — por quê (card de origem).
- **<regra>** — <motivo> (<KEY>)

## Não fazer
- <o que já deu problema> (<KEY>)

## Como testar
- `<comando>`: <o que prova>

## Exceções por repo
| Repo | Diferença | Motivo |
|---|---|---|

## Origem
- <KEY>: <decisão que ele criou>
