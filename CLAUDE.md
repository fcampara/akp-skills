# AKP — engine

Antes de editar este repositório, ler `AGENTS.md`. Ele é o contexto de agente. Este arquivo existe para o Claude Code carregar a mesma regra.

Guardião do engine: `agents/guardiao/AGENT.md` (sub-agente `akp-guardiao`). Fase atual: trabalho direto na `main`.

Este clone é o engine. Corpus de cada contexto fica fora (`~/projects/context/<nome>/`).

Demanda segue `flows/`. Agente solo e time OpenBot executam os mesmos estados. Dono em `roles/<id>/ROLE.md`. Skill de quem executa em `skills/catalog.yml`.

```bash
./tests/hooks/test-session-start.sh
pytest skills/ scripts/tests/test_catalog.py
./scripts/verify.sh --context ~/projects/context/<nome>
eval "$(fnm env)" && fnm use && npm run viewer -- --context ~/projects/context/<nome>
```
