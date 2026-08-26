# Cursor — mapeamento de ações AKP

Skills nomeiam **ações**. Neste harness:

| Ação | Ferramenta |
|---|---|
| Invocar skill | Ferramenta nativa de skill do Cursor; senão ler `skills/<nome>/SKILL.md` |
| Ler / editar arquivo | Read / StrReplace / Write |
| Shell | Shell |
| Buscar no código | Grep / Glob |
| Subagente | Task (se disponível); senão inline |
| Todos | TodoWrite se disponível; senão checklist no chat |

Scripts do engine: `{plugin_root}/skills/akp-knowledge/scripts/` e
`{plugin_root}/skills/akp-analyse/scripts/`. Não use `~/.cursor/skills/...` —
o plugin é o clone.
