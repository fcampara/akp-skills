# Fluxos do time AKP

Fluxos genéricos entre os papéis de `roles/`. Nomes de ambiente, branch e status vêm do profile do contexto (`environments`, `gitflow`, o fluxo do tracker (`.akp/tools/<tracker>/workflow.yml`), `policies`).

| Arquivo | Quando |
|---|---|
| [feature.md](feature.md) | card novo até a entrega para produção (repo com e sem ambiente de integração) |
| [bug.md](bug.md) | erro em produção ou pedido que falhou |
| [qa-fail.md](qa-fail.md) | QA reprovou |
| [paralelismo.md](paralelismo.md) | fan-out entre agentes e dentro de cada agente |
| [economia-de-tokens.md](economia-de-tokens.md) | escolha de modelo, scripts, mensagens |
| [melhoria-continua.md](melhoria-continua.md) | atritos, ajustes e o caminho de volta para o AKP |
