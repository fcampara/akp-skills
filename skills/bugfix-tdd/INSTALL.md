# Instalar `bugfix-tdd`

Canónico: `{engine_root}/skills/bugfix-tdd/` (clone AKP). Fallback global:
symlink `~/.cursor/skills/bugfix-tdd` → o clone (`scripts/install.sh`).

Não criar skills em `~/.cursor/skills-cursor/` (reservado ao Cursor).

## Cursor / Claude (plugin AKP)

O clone **é** o plugin. Skills em `skills/`. Depois de apontar o Cursor
para a pasta do engine (ou `claude plugin link`), a skill aparece.

Fallback: `{engine_root}/scripts/install.sh`

## Outras apps

Symlink da **mesma pasta do clone** (não copiar conteúdo):

| App | Destino típico |
|-----|----------------|
| Cursor | `~/.cursor/skills/bugfix-tdd` |
| Claude Code | `~/.claude/skills/bugfix-tdd` |
| Agents | `~/.agents/skills/bugfix-tdd` |

Uma pasta no engine, vários apontadores — **não** divergir.

## Overlay por projeto (opcional)

No **repo de produto**:

```text
.cursor/skills/bugfix-tdd/overlay.md
```

Modelo: [templates/overlay.md](templates/overlay.md). Incluir `project:`.
O núcleo faz Gate 0 e lê esse ficheiro. Não duplicar o workflow.

## Post-mortem (sob demanda)

Ao concluir o ciclo, a skill pergunta se o usuário deseja gerar o post-mortem.
Quando solicitado, grava na pasta AKP do projeto apontado:
`{context_root}/docs/bugfix-postmortems/YYYY-MM-DD-HH-mm-<slug>.md`
(ver [templates/postmortem.md](templates/postmortem.md)). **Nunca** grava em `{engine_root}`.

## Verificar

1. Nova conversa → a skill `bugfix-tdd` aparece
2. Repo **sem** overlay → Gate 0 diz `Overlay: nenhum` e pergunta o projeto
3. Repo com overlay → lê `project:` e não inventa paths de outro produto
