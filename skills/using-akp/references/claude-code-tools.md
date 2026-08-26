# Claude Code — mapeamento de ações AKP

Skills nomeiam **ações**. Neste harness:

| Ação | Ferramenta |
|---|---|
| Invocar skill | `Skill` nativa; senão ler `skills/<nome>/SKILL.md` |
| Ler / editar arquivo | Read / Edit / Write |
| Shell | Bash |
| Buscar no código | Grep / Glob |
| Subagente | Task / subagent se disponível; senão inline |
| Todos | TodoWrite se disponível; senão checklist no chat |

Scripts do engine: `{plugin_root}/skills/akp-knowledge/scripts/` e
`{plugin_root}/skills/akp-analyse/scripts/`. `{plugin_root}` = `CLAUDE_PLUGIN_ROOT`
(o clone). Não use `~/.cursor/skills/...`.
