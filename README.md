# AKP — Architecture Knowledge Platform

Engine genérico de análise/refinamento de sistemas. Conhecimento de cada
contexto mora no repo de contexto (`~/projects/context/<nome>/`), não aqui.

## Instalar as skills (Cursor, Claude Code, GitHub Copilot, …)

O `npx skills` (Vercel Labs) é o instalador. Ele lê `skills/*/SKILL.md` e
symlinka para o diretório de cada agente. **Instalação global na máquina**,
não dentro de cada repo de produto.

Quando o GitHub existir:

```bash
npx skills add <owner>/akp -g --skill '*' \
  --agent cursor --agent claude-code --agent github-copilot -y
```

Todos os agentes detectados na máquina:

```bash
npx skills add <owner>/akp -g --skill '*' --agent '*' -y
```

Nesta máquina, até o `origin` existir, o clone local é a fonte:

```bash
./scripts/install.sh
# equivalente:
npx skills add ~/projects/akp -g --skill '*' \
  --agent cursor --agent claude-code --agent github-copilot -y
```

Depois: `akp-init` (registry `~/.akp/config.yml` + `engine_root` + contexto).
`render.py` e o esqueleto de `.akp/` viajam **dentro** das skills
(`akp-analyse/scripts/`, `akp-init/templates/`). `verify.sh` continua no clone.

## Layout

```
skills/                 # alvo do `npx skills add <owner>/akp`
  akp-init/             # SKILL.md + templates/context/
  akp-analyse/          # SKILL.md + report-template.md + scripts/{packs,render}.py
  akp-knowledge/        # SKILL.md + scripts Python + contracts
  akp-agent-md/
  akp-refine/
  akp-implement/
  akp-git/
  akp-postman/
packages/viewer/        # fase 4
packages/cli/           # opcional
scripts/                # install.sh, verify.sh (não viajam no npx skills)
templates/context/      # symlink → skills/akp-init/templates/context/
```

Registry da máquina: `~/.akp/config.yml` (`engine_root` aponta para este repo).

## Verificação contra golden do contexto

O snapshot vive no **contexto**, não no engine:

```bash
./scripts/verify.sh --context ~/projects/context/<nome>
```

Espera `{context}/docs/superpowers/golden/pre-akp/` com saídas de
`validate`, `retrieve` (`flow-*.json`, `search-*.json`) e, se existir, o
`build_graph.py` legado em `{context}/docs/tools/` para paridade de grafo.
