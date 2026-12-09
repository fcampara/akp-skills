# AKP — engine (este repositório)

Você está no **monorepo do engine AKP**, não num repositório de produto nem num corpus de contexto.

## Princípio multi-agent

O AKP é **agnóstico de agente de IA** (Cursor, Claude Code, Codex, Copilot, Windsurf, Cline ou qualquer agente com acesso a arquivos e shell).

- Runtime: clone local (`{engine_root}` em `~/.akp/config.yml`; fallback `plugin_root` do hook). Casca de plugin em `.cursor-plugin/`, `.claude-plugin/` e `hooks/`; qualquer outro agente lê `skills/*/SKILL.md` diretamente ou via symlink (`~/.agents/skills/`). Sem marketplace.
- Corpus de cada contexto vive **fora** deste repo (`~/projects/context/<nome>/` via `~/.akp/config.yml`), nunca aqui.
- Regras de desenvolvimento deste monorepo (ex.: TDD/planejamento do engine) **não** devem ser misturadas com o uso das skills `akp-*` em projetos de produto.

## Arquitetura

- `skills/` — fonte única das skills (`using-akp`, `akp-*`, `bugfix-tdd`, `node-deps-upgrade`) e seus scripts Python/Bash:
  - `skills/akp-config/scripts/` — `preflight.sh`, `akp_config.py` (`check`/`set`)
  - `skills/akp-knowledge/scripts/` — `retrieve_knowledge.py`, `build_graph.py`, `validate_knowledge.py`
  - `skills/akp-analyse/scripts/` — `packs.py`, `render.py`
  - `skills/akp-git/scripts/` — `git_guard.py`
- `hooks/` — `session-start` e `run-hook.cmd` (injeta `using-akp` em harnesses compatíveis)
- `packages/viewer/` — canvas React Flow + Elk para visualizar o grafo de um contexto
- `scripts/` — `install.sh`, `verify.sh`, `compare_retrieve.py`
- `tests/` — testes dos hooks (`tests/hooks/test-session-start.sh`)

## Comandos úteis

```bash
# Testes do hook de session-start
./tests/hooks/test-session-start.sh

# Testes Python dos scripts das skills
pytest skills/

# Verificação contra um contexto real
./scripts/verify.sh --context ~/projects/context/<nome>

# Viewer (Node gerenciado via fnm)
eval "$(fnm env)" && fnm use
npm run viewer -- --context ~/projects/context/<nome>
```

## Convenções do repo

- Variável canônica da raiz do clone nas skills: **`{engine_root}`**.
- Nunca hardcodar nomes de empresa, contextos específicos ou ferramentas exclusivas de um único agente dentro das skills genéricas.
- Ao editar qualquer skill em `skills/`, validar que não houve regressão em `tests/hooks/test-session-start.sh` e nos testes `pytest` afetados.
