# AKP — Architecture Knowledge Platform

Engine genérico de análise/refinamento de sistemas. Conhecimento de cada empresa
mora no repo de contexto (`~/projects/context/<empresa>/`), não aqui.

Spec: `~/projects/context/cerc/docs/superpowers/specs/2026-08-26-akp-plataforma-multi-contexto-design.md`

## Layout

```
skills/                 # alvo do `npx skills add`; cada pasta tem SKILL.md
  akp-init/
  akp-analyse/
  akp-knowledge/        # scripts Python + contracts (viajam no install)
  akp-agent-md/
  akp-refine/
  akp-implement/
  akp-git/
  akp-postman/
packages/viewer/        # fase 4
packages/cli/           # opcional
scripts/                # install.sh, render.py, verify.sh (não distribuídos via npx skills)
templates/context/      # esqueleto de `.akp/` para contexto novo
```

Registry da máquina: `~/.akp/config.yml` (`engine_root` aponta para este repo).

## Verificação pós-migração

Golden da CERC é capturado **antes** de mover as tools. Depois:

```bash
./scripts/verify.sh --context ~/projects/context/cerc
```

Sem snapshot em `~/projects/context/cerc/docs/superpowers/golden/pre-akp/` a fase 1 não fecha.
