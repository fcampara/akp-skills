# AKP — Architecture Knowledge Platform

Engine genérico de análise/refinamento de sistemas. Conhecimento de cada
contexto mora no repo de contexto (`~/projects/context/<nome>/`), não aqui.

Distribuição: **clone privado**. Sem marketplace.

## Instalar (Cursor + Claude Code)

O clone **é** o plugin. Skills em `skills/`; casca por harness em
`.cursor-plugin/` e `.claude-plugin/`; bootstrap no `hooks/session-start`.

1. Clone este repo (privado).
2. `engine_root` em `~/.akp/config.yml` = path do clone.
3. Apontar o agente para **esta pasta**:

**Cursor** — Settings → Plugins → Add / Install from folder → selecione o clone.
Reinicie o Agent chat (o hook só injeta no `sessionStart`).

**Claude Code** — instalar plugin a partir do path local (sem marketplace):

```bash
# CLI (versão recente):
claude plugin link /caminho/do/clone/akp
```

Se o CLI da sua versão não tiver `link`, registre o diretório nas settings de
plugins locais apontando para o clone (o contrato é `.claude-plugin/plugin.json`
+ `hooks/hooks.json` na raiz). Nova sessão depois de ligar.

O hook injeta `using-akp` (quando carregar `akp-*`). **Não** injeta Superpowers.
Pedido de UI/CSS não dispara analyse.

Fallback se o plugin do harness não carregar: `./scripts/install.sh` (npx skills
para Cursor/Claude/Copilot + symlink ao clone).

Depois: skill `akp-init` (registry + contexto). Scripts Python ficam em
`skills/<id>/scripts/`. Contexto de agente: `AGENTS.md` (Cursor) e `CLAUDE.md`
(ponteiro para o mesmo arquivo no Claude Code).

## Layout

```
.cursor-plugin/plugin.json
.claude-plugin/plugin.json      # sem marketplace.json
hooks/                          # session-start injeta using-akp
flows/                          # máquina de estados (feature, bug, qa-fail, moments.yml)
roles/                          # papéis genéricos + team.yml
skills/                         # skills; mapa papel→skill em catalog.yml
tools/                          # um pacote por ferramenta
packages/viewer/                # canvas React Flow + Elk (npm run viewer)
scripts/                        # install.sh, verify.sh, tests/test_catalog.py
templates/context/              # symlink → skills/akp-init/templates/context/
```

## Verificação

```bash
./scripts/verify.sh --context ~/projects/context/<nome>
./tests/hooks/test-session-start.sh
pytest skills/ scripts/tests/test_catalog.py
```

## Viewer

```bash
eval "$(fnm env)" && fnm use
npm run viewer -- --context ~/projects/context/<nome>
```
