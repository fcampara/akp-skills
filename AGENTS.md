# AKP — engine (este repositório)

Você está no **monorepo do engine**, não num repo de produto.

- Runtime: plugin Cursor/Claude a partir **deste clone** (`.cursor-plugin/`, `.claude-plugin/`, `hooks/`). Sem marketplace.
- Corpus: `~/projects/context/<nome>/` via `~/.akp/config.yml`. Default de produção: `cerc`.
- Superpowers (brainstorm, TDD, writing-plans) vale **só para desenvolver o AKP**. Não misturar com `akp-analyse` / `akp-refine` de um serviço.
- Skills em `skills/` nomeiam ações, não `~/.cursor/skills`. Scripts: `skills/akp-knowledge/scripts/` e `skills/akp-analyse/scripts/`.
