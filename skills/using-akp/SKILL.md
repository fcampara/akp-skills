---
name: using-akp
description: >-
  Bootstrap do plugin AKP, injetado no session-start. Não usar para implementar
  produto nem para metodologia de construção de software. Se o pedido for
  análise de app, knowledge, refine, AGENT.md de produto, git de entrega,
  configuração/validação da instalação (akp-config), Postman de API, atualização controlada de dependências Node (ncu /
  node-deps-upgrade), ou bugfix com TDD (bugfix), carregar a skill
  correspondente.
---

<SUBAGENT-STOP>
Se você foi despachado como subagente para uma tarefa específica, ignore este skill.
</SUBAGENT-STOP>

# AKP — quando carregar uma skill

Bootstrap genérico para **qualquer agente de IA**. As skills `akp-*` entendem
**sistema existente** (corpus + código); elas não substituem fluxos de
construção de feature. Bug/regressão de produto → `bugfix` (tabela abaixo).

## Gatilho (só então carregar a skill da tabela)

| Pedido | Skill |
|---|---|
| Registry / contexto ausente, instalar AKP | `akp-init` |
| Validar instalação, dependência faltando (python3, fnm), alterar configuração, registrar outro contexto, ligar pack | `akp-config` |
| Analisar app, mapa de fluxo, quem publica/consome | `akp-analyse` |
| Retrieve, o que sabemos, enriquecer docs/ | `akp-knowledge` |
| Refinar atividade, TASKS/STACK/ROADMAP | `akp-refine` |
| `AGENTS.md` / `AGENT.md` na raiz do repo de produto | `akp-agent-md` |
| Implementar Task do refine | `akp-git` iniciar atividade, depois `akp-implement` |
| Code review + simplificação do diff antes do commit | `akp-review` |
| Commit / PR / branch de entrega / cherry-pick | `akp-git` |
| Collection Postman / CURLS | `akp-postman` |
| Atualizar dependências Node / ncu / `node-deps-upgrade` | `node-deps-upgrade` |
| Bug, regressão, erro, stuck/timeout, `/bugfix` | `bugfix` |

Fora dessa tabela: **não** puxar AKP. CSS, componente, teste de UI, “vamos construir X” não são AKP. `node-deps-upgrade` e `bugfix` não usam corpus por omissão — são skills reutilizáveis que viajam no engine. `bugfix` pergunta ao final se deve gerar post-mortem na pasta AKP do projeto (`{context_root}/docs/bugfix-postmortems/`), e não no engine.

## Como carregar

1. Anunciar `Using <nome> to <objetivo>`.
2. Seguir o `SKILL.md` em `{engine_root}/skills/<nome>/SKILL.md`.
3. Se o agente tiver carregador nativo de skill, use-o. Senão, leia o `SKILL.md` diretamente com a ferramenta de leitura de arquivo — esse é o mecanismo padrão multi-agent, não um bypass.

## Contexto e scripts

- `{engine_root}`: chave `engine_root` em `~/.akp/config.yml` (fallback: `plugin_root` impresso pelo hook de session-start).
- `{context_root}`: `--context` → `AKP_CONTEXT` → `~/.akp/config.yml` (`default_context`).
- Registry ausente → `akp-init`. Erro de configuração ou runtime (aviso `AKP: runtime incompleto`) → `akp-config check`. Não adivinhar empresa.
- Scripts Python/Bash: `{engine_root}/skills/akp-config/scripts/` (`check`/`set` + `preflight.sh`), `{engine_root}/skills/akp-knowledge/scripts/`, `{engine_root}/skills/akp-analyse/scripts/` e `{engine_root}/skills/akp-git/scripts/git_guard.py`.

## Portões das skills (não pular)

- Analyse: contexto resolvido + **nome da aplicação**. Sem app → perguntar. Sem tracker.
- Refine: tracker só se o profile declarar capability **e** estiver disponível.
- Knowledge: retrieve antes de grep amplo no código.

## Prioridade de workflows

Se o agente também tiver skills de metodologia de desenvolvimento (planejamento, TDD genérico, etc.), elas **não** rodam no lugar de um `akp-analyse` / `akp-refine` quando o humano pedir mapa de fluxo ou refinamento de atividade.

## Platform Adaptation (multi-agent)

Adaptações opcionais por agente (usar somente se o agente atual corresponder):

- Cursor: `references/cursor-tools.md`
- Claude Code: `references/claude-code-tools.md`
- Outros agentes (Codex, Copilot, Windsurf, Cline, CLI): usar as ferramentas nativas de leitura/edição/shell do agente e ler `{engine_root}/skills/<nome>/SKILL.md` diretamente.

Instruções do humano (`AGENTS.md`, `CLAUDE.md`, pedido direto) prevalecem sobre skills.
