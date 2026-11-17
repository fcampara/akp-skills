# Skills sugeridas no refine e no implement — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:executing-plans. Steps use checkbox (`- [ ]`) syntax.

**Goal:** Refine grava "Skills sugeridas" por Task no `TASKS.md`; implement carrega essas skills antes de codar.

**Architecture:** Só texto de skill (sem script). Refine ganha passo 8b + seção na Saída; implement ganha passo 2b (Modo A) e sugestão entre instaladas no Modo B.

**Spec:** `docs/superpowers/specs/2026-11-17-akp-skills-sugeridas-design.md`

## Global Constraints

- Nunca instalar skill sem confirmação explícita do humano.
- Só domínio técnico da Task; nada de skill de processo/metodologia.
- Busca pública só se nenhuma instalada servir; via `npx skills find`; sem `npx` → pular e dizer.
- AKP não depende do `find-skills`.

## Review Focus

- Atividade refinada antes desta mudança (Task sem a linha) → implement segue sem sugestão.
- Skill listada mas não instalada → implement avisa e segue.

---

### Task 1: akp-refine

**Files:** Modify `skills/akp-refine/SKILL.md` (checklist após item 8; nova seção "Skills sugeridas" com formato; bloco `## Skills sugeridas` na Saída; anti-padrão "instalar skill sem confirmação").

- [ ] Step 1: Verify `grep -c "Skills sugeridas" skills/akp-refine/SKILL.md` → 0.
- [ ] Step 2: Edit.
- [ ] Step 3: Verify grep ≥ 3 (checklist, seção, Saída).
- [ ] Step 4: Commit `feat(akp-refine): sugerir skills por Task no TASKS.md`.

### Task 2: akp-implement

**Files:** Modify `skills/akp-implement/SKILL.md` (Modo A passo 2b; Modo B passo 3 menciona sugestão entre instaladas; anti-padrão).

- [ ] Step 1: Verify `grep -c "Skills sugeridas" skills/akp-implement/SKILL.md` → 0.
- [ ] Step 2: Edit.
- [ ] Step 3: Verify grep ≥ 2; `python3 -m pytest skills -q` e `bash tests/hooks/test-session-start.sh` verdes.
- [ ] Step 4: Commit `feat(akp-implement): carregar skills sugeridas da Task`.
