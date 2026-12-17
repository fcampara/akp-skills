# Fluxos do time AKP

Máquina de estados da demanda. O agente solo (`using-akp`) e o time (OpenBot) executam o mesmo passo, com o mesmo dono (`roles/<id>/ROLE.md`) e a mesma saída. Nomes de ambiente, branch e status do quadro vêm do profile do contexto (`environments`, `gitflow`, `.akp/tools/<tracker>/workflow.yml`, `policies`). O id do momento é `moments.yml`.

| Arquivo | Quando |
|---|---|
| [moments.yml](moments.yml) | vocabulário fixo de status; o tracker do local traduz o id |
| [feature.md](feature.md) | card novo até a entrega para produção (repo com e sem ambiente de integração) |
| [bug.md](bug.md) | erro em produção ou pedido que falhou |
| [qa-fail.md](qa-fail.md) | QA reprovou |
| [paralelismo.md](paralelismo.md) | fan-out entre agentes e dentro de cada agente |
| [economia-de-tokens.md](economia-de-tokens.md) | escolha de modelo, scripts, mensagens |
| [melhoria-continua.md](melhoria-continua.md) | atritos, ajustes e o caminho de volta para o AKP |
