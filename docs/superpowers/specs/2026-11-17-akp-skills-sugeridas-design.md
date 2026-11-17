# Skills sugeridas no refine e no implement (design curto)

Data: 2026-11-17
Status: aguardando aprovação do humano
Repo: `~/projects/akp`. Skills `akp-refine` e `akp-implement`.

## Intenção

Sempre que o humano usar o refine ou o implement, o AKP deve sugerir quais skills usar em cada Task, para ajudar a decisão. Inspiração: `find-skills` (vercel-labs), que busca no catálogo público (`npx skills find`, skills.sh) e instala.

## Abordagens

| | Abordagem | Escolha |
|---|---|---|
| A | Refine sugere por Task e grava no `TASKS.md`; implement só carrega o que está gravado | **Escolhida pelo humano** |
| B | Refine e implement sugerem, cada um na sua hora | Descartada: duas sugestões possivelmente divergentes para a mesma Task |
| C | Só o implement sugere | Descartada: sugestão chega depois do plano fechado |

## Desenho

**Refine — novo passo 8b do checklist (depois do `TASKS.md`):**

1. Para cada `## Task N`, olhar o domínio técnico da Task (stack do repo no `STACK.md`, o que a Task altera).
2. Casar primeiro com as skills **já disponíveis no harness** (a lista que o agente recebe na sessão; fallback: `ls ~/.agents/skills ~/.claude/skills ~/.cursor/skills`).
3. Só se nenhuma instalada cobrir o domínio: buscar no catálogo público (`npx skills find <termos>`; seguir os critérios de qualidade do `find-skills`: preferir 1K+ instalações e fonte conhecida). Sem `npx` → pular a busca e dizer isso.
4. Gravar no `TASKS.md`, dentro da Task:

   ```markdown
   **Skills sugeridas:**
   - `angular-componente` — componente novo no DS
   - candidata (não instalada): `owner/repo@skill` — <motivo> (<instalações>, <fonte>) → `npx skills add owner/repo@skill -g`
   ```

   Nenhuma aplicável → `**Skills sugeridas:** nenhuma`.
5. Mostrar o resumo na Saída do refine (nova seção `## Skills sugeridas`).

**Implement — Modo A, passo 2b (depois de ler o `TASKS.md`):**

- Carregar as skills instaladas listadas na Task N antes de escrever código.
- Skill listada mas não disponível (ou candidata não instalada) → avisar e seguir; não bloqueia, não instala.
- Task sem a linha (atividade refinada antes desta mudança) → seguir sem sugestão; não refazer o refine.

**Implement — Modo B (padrão, sem refine)** — decisão minha: sugerir só entre as **instaladas**, no relatório de auditoria, sem busca pública. Motivo: o Modo B não tem `TASKS.md` onde gravar a decisão.

## Regras

- Nunca instalar skill sem confirmação explícita do humano (refine e implement).
- Sugestão é sobre o **domínio técnico** da Task (framework, testes, IaC, a11y…). Não sugerir skills de processo/metodologia (brainstorming, writing-plans, TDD genérico) — mantém a regra do AKP de não empurrar metodologia de terceiros (decisão minha).
- AKP não empacota nem depende do `find-skills`; usa `npx skills find` diretamente quando precisa.
- Atualizar Task existente: enriquecer a linha, não sobrescrever (regra geral do refine).

## Não-objetivos

- Script/índice de skills no engine.
- Campo novo no `profile.yml` (ligar/desligar busca pública) — fica para quando houver pedido.

## Deixado para o builder

- Texto exato dos passos nas duas SKILL.md e do esqueleto mínimo do `TASKS.md`.
