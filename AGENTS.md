# AKP — engine (este repositório)

Você está no **monorepo do engine AKP**, não num repositório de produto nem num corpus de contexto.

## Princípio multi-agent

O AKP é **agnóstico de agente de IA** (Cursor, Claude Code, Codex, Copilot, Windsurf, Cline ou qualquer agente com acesso a arquivos e shell).

- Runtime: clone local (`{engine_root}` em `~/.akp/config.yml`; fallback `plugin_root` do hook). Casca de plugin em `.cursor-plugin/`, `.claude-plugin/` e `hooks/`; qualquer outro agente lê `skills/*/SKILL.md` diretamente ou via symlink (`~/.agents/skills/`). Sem marketplace.
- Corpus de cada contexto vive **fora** deste repo (`~/projects/context/<nome>/` via `~/.akp/config.yml`), nunca aqui.
- Regras de desenvolvimento deste monorepo (ex.: TDD/planejamento do engine) **não** devem ser misturadas com o uso das skills `akp-*` em projetos de produto.

## Guardião do engine

Mudança, dúvida ou revisão neste repo passa pelo guardião: `agents/guardiao/AGENT.md` (missão, invariantes, mapa de conhecimento das skills, processo de mudança e portão de saída). Claude Code: sub-agente `akp-guardiao` em `.claude/agents/`. Fase atual: trabalho direto na `main`.

## Demanda

`flows/` é a máquina de estados. O agente solo (`using-akp`) e o time (OpenBot) executam o mesmo estado, com o mesmo dono e o mesmo critério de saída. O próximo estado abre quando a saída do atual está cumprida. Produção continua em `policies.human_approval`.

- Pipeline: `flows/feature.md`, `flows/bug.md`, `flows/qa-fail.md`. Fan-out só dentro do estado: `flows/paralelismo.md`.
- Dono do estado: `roles/<id>/ROLE.md`. Papéis do time: `roles/team.yml`.
- Skill de quem executa: `skills/catalog.yml`. Não copiar essa lista para cá.
- Momento no tracker: id em `flows/moments.yml`. O nome no quadro do local vem de `{context_root}/.akp/tools/<tracker>/workflow.yml`.
- `scripts/tests/test_catalog.py` falha se o `ROLE.md` cita skill que o catálogo não deu àquele papel. O sentido inverso (catálogo entrega skill que o `ROLE.md` não lista) ainda passa.

## Arquitetura

- `flows/` — máquina de estados da demanda (`moments.yml` = vocabulário de status).
- `roles/` — papéis genéricos (`ROLE.md`, `team.yml`).
- `skills/` — skills e `skills/<id>/scripts/`. Mapa papel → skill: `skills/catalog.yml`.
- `tools/` — um pacote por ferramenta (`TOOL.md`, `tool.yml`, `scripts/`).
- `hooks/` — `session-start` injeta `using-akp`. Não injeta este arquivo; Claude Code lê `CLAUDE.md`, que aponta para cá.
- `packages/viewer/` — canvas React Flow + Elk do grafo de um contexto.
- `scripts/` — `install.sh`, `verify.sh`, `compare_retrieve.py`, `tests/test_catalog.py`.
- `tests/` — `tests/hooks/test-session-start.sh`.

## Comandos úteis

```bash
# Testes do hook de session-start
./tests/hooks/test-session-start.sh

# Testes Python dos scripts das skills e do catálogo de papéis
pytest skills/ scripts/tests/test_catalog.py

# Verificação contra um contexto real
./scripts/verify.sh --context ~/projects/context/<nome>

# Viewer (Node gerenciado via fnm)
eval "$(fnm env)" && fnm use
npm run viewer -- --context ~/projects/context/<nome>
```

## Convenções do repo

- Variável canônica da raiz do clone nas skills: **`{engine_root}`**.
- Nunca hardcodar nomes de empresa, contextos específicos ou ferramentas exclusivas de um único agente dentro das skills genéricas.
- Ao editar skill em `skills/`: `./tests/hooks/test-session-start.sh` e o `pytest` do script afetado.
- Ao editar `roles/` ou `skills/catalog.yml`: `pytest scripts/tests/test_catalog.py`.
