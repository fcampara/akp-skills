# Adaptadores — Cursor, Claude e outras apps

O fluxo (fases, TDD, diagnóstico) é o mesmo. Só muda **como** invocar ferramentas.

## Cursor

- Skill: `{engine_root}/skills/bugfix-tdd/` (plugin) ou symlink em `~/.cursor/skills/bugfix-tdd`
- Input: `$ARGUMENTS` se o comando passar argumentos
- Sub-agente: ferramenta `Task` (`explore`, `generalPurpose`, critics/reviewers se existirem no workspace)
- Perguntas estruturadas: `AskQuestion` quando houver múltipla escolha
- Overlay: `.cursor/skills/bugfix-tdd/overlay.md` no **workspace alvo**

## Claude Code

- Plugin a partir do clone, ou symlink `~/.claude/skills/bugfix-tdd` → engine
- Input: `$ARGUMENTS`
- Sub-agente: `Task` / `Agent` conforme o harness
- Overlay: o mesmo `overlay.md` do workspace (Cursor ou `.claude/skills/bugfix-tdd/overlay.md`)

## Outras apps (Codex, Windsurf, Aider, …)

1. Apontar a skill para esta pasta (cópia ou symlink) — ver [INSTALL.md](INSTALL.md)
2. Sub-agente: o mecanismo de agente aninhado do harness; se **não** existir, o agente principal faz a consulta crítica **em voz alta** (hipóteses + evidência) sem fingir que despachou um sub-agente
3. Não usar nomes de ferramenta Cursor (`Task`, `AskQuestion`) se o harness não as tiver

## Regras comuns

- Ler [detect.md](detect.md) **antes** de código
- Referências desta skill: um nível de profundidade
- Overlay do **workspace actual** ganha sobre memória de outro repo
