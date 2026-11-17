---
name: using-akp
description: >-
  Bootstrap do plugin AKP, injetado no session-start. Não usar para implementar
  produto nem para metodologia de construção de software. Se o pedido for
  análise de app, knowledge, refine, AGENT.md de produto, git de entrega,
  configuração/validação da instalação (akp-config), Postman de API, atualização controlada de dependências Node (ncu /
  node-deps-upgrade), ou bugfix com TDD (bugfix-tdd), carregar a skill
  correspondente.
---

<SUBAGENT-STOP>
Se você foi despachado como subagente para uma tarefa específica, ignore este skill.
</SUBAGENT-STOP>

# AKP — quando carregar uma skill

Isto **não** é Superpowers. Não brainstormar, não writing-plans, não TDD
de construção do engine por causa deste bloco. Bug/regressão de produto →
`bugfix-tdd` (tabela abaixo).

As skills `akp-*` entendem **sistema existente** (corpus + código). Elas não substituem o fluxo de construir feature.

## Gatilho (só então carregar a skill da tabela)

| Pedido | Skill |
|---|---|
| Registry / contexto ausente, instalar AKP | `akp-init` |
| Validar instalação, dependência faltando (python3, fnm), alterar configuração, registrar outro contexto, ligar pack | `akp-config` |
| Analisar app, mapa de fluxo, quem publica/consome | `akp-analyse` |
| Retrieve, o que sabemos, enriquecer docs/ | `akp-knowledge` |
| Refinar atividade, TASKS/STACK/ROADMAP | `akp-refine` |
| AGENT.md na raiz do repo de produto | `akp-agent-md` |
| Implementar Task do refine | `akp-git` iniciar atividade, depois `akp-implement` |
| Commit / PR / branch de entrega / `cerc-git` | `akp-git` |
| Collection Postman / CURLS | `akp-postman` |
| Atualizar dependências Node / ncu / `node-deps-upgrade` | `node-deps-upgrade` |
| Bug, regressão, erro, stuck/timeout, `/bugfix-tdd` | `bugfix-tdd` |

Fora dessa tabela: **não** puxar AKP. CSS, componente, teste de UI, “vamos construir X” não são AKP. `node-deps-upgrade` e `bugfix-tdd` não usam corpus por omissão — são skills reutilizáveis que viajam no plugin. `bugfix-tdd` grava post-mortem no engine (`docs/bugfix-postmortems/<projeto>/`).

## Como carregar

1. Anunciar `Using <nome> to <objetivo>`.
2. Seguir o SKILL.md **da pasta desta skill no plugin** (irmã de `using-akp/`).
3. Se o harness tiver ferramenta nativa de skill, use-a. Senão: ler o `SKILL.md` com a ferramenta de arquivo — isso é o mecanismo certo, não um bypass.

## Contexto e scripts

- `context_root`: `--context` → `AKP_CONTEXT` → `~/.akp/config.yml` (`default_context`).
- Registry ausente → `akp-init`. Erro de configuração ou runtime (aviso `AKP: runtime incompleto`) → `akp-config check`. Não adivinhar empresa.
- Scripts Python: `{plugin_root}/skills/akp-config/scripts/` (check/set + `preflight.sh`), `{plugin_root}/skills/akp-knowledge/scripts/`, `{plugin_root}/skills/akp-analyse/scripts/` e `{plugin_root}/skills/akp-git/scripts/git_guard.py`.
- `{plugin_root}` é a raiz do clone (pasta que contém `skills/`). O hook de session-start imprime esse path.

## Portões das skills (não pular)

- Analyse: contexto resolvido + **nome da aplicação**. Sem app → perguntar. Sem Jira.
  Evidência K8s → `deploy_namespace` na ficha **e** na Saída (`deploy: namespace=`).
  Clientes HTTP → aresta por **path** no corpus (`2d`); Consul sem host não zera o grafo.
  BFF-proxy com `api:<app>`: `integrates_with` sai do **`api:`** (facade).
- Refine: tracker só se o profile declarar capability **e** estiver disponível.
- Knowledge: retrieve antes de grep amplo no código.

## Prioridade se Superpowers também estiver instalado

Processo Superpowers (brainstorm / TDD / plano) **não** roda no lugar de um analyse/refine. Se o humano pediu mapa de fluxo ou DEP-XXXX, AKP primeiro. Superpowers no desenvolvimento **deste** repo (`akp`), não no uso do corpus.

## Platform Adaptation

Se o harness aparecer aqui, leia o mapeamento de ferramentas:

- Cursor: `references/cursor-tools.md`
- Claude Code: `references/claude-code-tools.md`

Instruções do humano (CLAUDE.md, AGENTS.md, pedido direto) prevalecem sobre skills.
