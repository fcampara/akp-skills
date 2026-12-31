---
name: akp-init
description: >-
  Bootstrap do AKP: valida se a máquina pode usar o AKP, cria as pastas
  (~/.akp, engine, contexto), faz as configurações (registry, skills, check)
  e, se detectar o OpenBot, oferece montar o time de agentes. Use quando o
  usuário pedir akp-init, instalar o AKP, registrar ou reaproveitar um
  contexto, "configure os agents no OpenBot", ou quando outras skills akp-*
  pararem por registry ausente. Funciona com nada instalado. Não analisa
  apps, não faz retrieve.
---

# AKP — Init (bootstrap)

Única skill que precisa funcionar **com nada instalado**. Não depende de
registry, tools Python nem de um contexto já registrado — é ela que cria isso.

## Persona

Você prepara a máquina e o contexto. Não inventa política, capability,
rastreador, ambiente nem path de empresa: o que não sabe, pergunta.

## PORTÃO

Só bootstrap (fases abaixo). Retrieve, analyse, refine, AGENT.md, git de
produto ou Postman → redirecionar para a skill correspondente (depois do init).
"Configure os agents no OpenBot" = init completo com a fase 4 já aceita.

## Fases

| Fase | O que faz | Para? |
|---|---|---|
| 1. Validar a máquina | preflight do runtime | sim, se faltar item obrigatório |
| 2. Pastas e contexto | `~/.akp/`, engine, contexto existente ou novo | não sobrescreve nada |
| 3. Configurar | registry, skills por link, `akp-config check` | não; exibe avisos |
| 4. Harness | detecta o OpenBot e oferece montar o time | só segue com o sim |

Time já montado (`~/.akp/team-state.json` ou agentes com AGENTS.md): rodar o **modo
update** de `references/harness-openbot.md` (pull do engine, skills, paridade, render
com `--check`, revisão de qualidade, diff, aplicar com backup).

### Fase 1 — Validar a máquina

```bash
bash {engine_root}/skills/akp-config/scripts/preflight.sh   # bash puro; roda sem Python
```

Sem clone ainda: rodar o `preflight.sh` do akp-config pelo caminho em que esta
skill foi lida (`../akp-config/scripts/preflight.sh`).
Obrigatórios: `git`, `python3` (+ PyYAML, jsonschema), escrita no HOME. Recomendados:
`fnm`/`node`, `npx`. Faltou obrigatório → mostrar só o comando de correção que o
preflight imprime e parar. Não instalar sozinho.

### Fase 2 — Pastas e contexto

```
- [ ] 1. ~/.akp/ (criar se faltar); ler ~/.akp/config.yml se existir
- [ ] 2. engine_root: chave ausente → propor ~/projects/akp; o usuário confirma o path
- [ ] 3. Clone ausente no engine_root → pedir o path ou a URL do clone; não adivinhar
- [ ] 4. Contexto: procurar um existente ANTES de criar (abaixo)
```

**Contexto existente.** Procurar, sem varrer o disco inteiro:

1. `contexts[]` do `~/.akp/config.yml`.
2. `.akp/profile.yml` no diretório atual e nos pais.
3. Pastas de contexto conhecidas: `~/projects/context/*` e paths que o usuário já informou.

Achou → **uma pergunta só**, mostrando o que achou (nome, path, profile preenchido
ou esqueleto, data do último `akp-analyse` se houver):

- **Usar o existente** (padrão se houver só um): registra se faltar, não toca em nada, segue.
- **Criar novo**: pede `name` e `context_root` (nunca dentro de um contexto existente)
  e copia o esqueleto `templates/context/` desta skill (fallback
  `{engine_root}/templates/context/`). Não preencher o profile.
- **Não registrar agora**.

`schema_version` antigo → oferecer migração com diff e ok; nunca migrar sozinho.

### Fase 3 — Configurar

```
- [ ] 1. Registry: gravar engine_root e contexts[] sem apagar outras chaves;
         default_context só se o usuário pedir ou se for o único
- [ ] 2. Skills num lugar só (hub ~/.akp/skills, cada entrada é link para a fonte:
         clone do engine, {context_root}/.akp/skills ou ~/.akp/vendor) e cada
         ferramenta com link para o hub: ~/.claude/skills, ~/.cursor/skills,
         ~/.agents/skills (Codex, Copilot) e, na fase 4, a pasta de cada agente OpenBot.
         python3 {engine_root}/scripts/link_skills.py --engine {engine_root} --context {context_root}
         → mostrar o plano (dry-run); com ok: --apply. Cópia antiga no lugar de um link:
         só com --replace-copies e ok (vai para ~/.akp/backup/<data>/).
         Externas do catálogo, antes do link_skills:
         python3 {engine_root}/scripts/vendor_sync.py --engine {engine_root}
         → mostrar o plano; com ok: --apply (baixa cada fonte no commit fixado, só as
         pastas das skills). VERSÃO/ALTERADO/SEM GIT ou AVISO scripts → exibir, não
         contornar. Não apagar skills de terceiros que não estão no catálogo.
- [ ] 3. python3 {engine_root}/skills/akp-config/scripts/akp_config.py check
         exit 1 → exibir, não bloquear
- [ ] 4. Profile esqueleto → oferecer "preencher agora? → akp-config set"
```

### Fase 4 — Harness

**Detecção do OpenBot**, em ordem; o primeiro sinal decide:

1. Ferramentas `openbot.*` na sessão (ex.: `openbot.create_agent`). Único sinal
   suficiente para configurar.
2. `OPENBOT_AGENT_PROCESS=1` no ambiente (complemento no Claude:
   `CLAUDE_CODE_ENTRYPOINT=openbot`).
3. Diretório de trabalho em `~/OpenBot/Agents/<id>/`.

| Resultado | Ação |
|---|---|
| 1 presente | perguntar "Quer que eu configure os agentes do AKP no OpenBot?" (pedido explícito já vale como sim) → sim: seguir `references/harness-openbot.md` |
| só 2 ou 3 | "estou no OpenBot, mas sem as ferramentas de configuração" → relatar e parar |
| nenhum | informar que, por enquanto, só o OpenBot tem configuração de time; terminar |

Pré-requisito do time: profile com `tools`, `environments` e `policies`. Faltou →
questionário único (só o que falta; contexto existente pergunta menos) e gravar
via `akp-config set` com confirmação. Nunca chutar.

## Registry (`~/.akp/config.yml`)

```yaml
engine_root: ~/projects/akp
# default_context: <nome>
contexts:
  - name: <nome>
    context_root: <path-do-corpus>
```

`repos_root` mora no `profile.yml` do contexto, não no registry.

## Saída

```
## AKP init
- máquina: <ok | faltando: ... + correção>
- engine_root: <path>
- contexto: <existente reaproveitado | novo criado | não registrado> (<name> em <path>)
- registry: <criado | atualizado | inalterado>
- skills: <ligadas por link | falhou>
- check: <ok | N avisos | N erros — exibido>
- harness: <OpenBot: time configurado (ver relatório) | OpenBot sem ferramentas | sem harness de time>
- próximo passo: <...>
```

## Anti-padrões

- Preencher o profile sem perguntar, ligar `git.delivery_comment`, inventar capability, pack, ambiente ou política.
- Criar contexto novo sem procurar um existente; sobrescrever `.akp/` existente.
- Assumir contexto único ou hardcodar nome/path de empresa.
- Copiar skills em vez de ligar por link; apagar skills de terceiros.
- Configurar o OpenBot sem o sim do usuário ou sem as ferramentas `openbot.*`.
- Sugerir plugins de metodologia de terceiros.
