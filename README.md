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

Depois: skill `akp-init` (registry + contexto). Scripts Python viajam nas
pastas `akp-knowledge/scripts` e `akp-analyse/scripts`.

## Layout

```
.cursor-plugin/plugin.json
.claude-plugin/plugin.json      # sem marketplace.json
hooks/                          # session-start + run-hook.cmd (padrão Superpowers)
skills/
  using-akp/                    # bootstrap (hook); não é skill de produto
  akp-init/                     # + templates/context/
  akp-analyse/                  # + report-template.md + scripts/{packs,render}.py
  akp-knowledge/                # + scripts Python + contracts
  akp-agent-md/ akp-refine/ akp-implement/ akp-git/ akp-postman/
  node-deps-upgrade/            # reutilizável; não usa corpus
  bugfix-tdd/                   # reutilizável; post-mortem em docs/bugfix-postmortems/<projeto>/
docs/bugfix-postmortems/        # um ficheiro por correção; slug do projeto obrigatório
packages/viewer/                # canvas React Flow + Elk (npm run viewer)
scripts/                        # install.sh, verify.sh
templates/context/              # symlink → skills/akp-init/templates/context/
```

## Verificação contra golden do contexto

```bash
./scripts/verify.sh --context ~/projects/context/<nome>
./tests/hooks/test-session-start.sh
```

## Viewer

```bash
eval "$(fnm env)" && fnm use
npm run viewer -- --context ~/projects/context/<nome>
```
