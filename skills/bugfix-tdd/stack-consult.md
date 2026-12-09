# Gate de stack + consulta crítica (Fase 1.5)

Alinhar o fix à stack do **workspace** e obter leitura crítica **antes** de escrever código.

## 1. Rotear para a skill de stack

Escolher pela origem do bug. Skills **só se existirem** no ambiente (global ou repo). Não abrir pastas `context/` inteiras — ler apenas 1–4 arquivos de referência relevantes da stack.

| Origem típica | Skill (se existir) |
|---------------|-------------------|
| API Nest | `nestjs` (Gate 0 dessa skill) |
| Next/React / UI | `nextjs-react` ou equivalente do repo |
| Schema / ORM / modelagem | `data-modeling` (+ Nest se só wiring) |
| Angular | skills Angular do ambiente |
| Só IaC/dashboard (overlay) | **nenhuma** skill de app; skip TDD se o overlay autorizar |

Full-stack → acionar **ambas**. Overlay do workspace pode acrescentar rotas (ex.: paths `apps/api/**`).

Fecho de stack: `code-review.md` + `anti-patterns.md` da skill tocada, se existirem.

## 2. Sub-agente consultivo (read-only)

Investiga e recomenda; **não** aplica o fix. Ver [adapters.md](adapters.md) se o harness não tiver `Task`.

| Foco | Tipo típico (Cursor) |
|------|----------------------|
| Localizar código | `explore` |
| Hipóteses multi-passo | `generalPurpose` |
| Arquitectura / camadas | `architecture-critic` se existir |
| Contrato API ↔ cliente | `consistency-critic` se existir |
| Etapa invisível / logs | **Fase 1.6** — [observability-consult.md](observability-consult.md) |

Reviewers de domínio (finanças, agenda, PII, segurança) **não** substituem este consultivo; entram no fecho se o overlay os listar.

Full-stack: um prompt por fronteira, em paralelo se o harness permitir.

### Prompt (modelo)

O sub-agente **não** tem o histórico. Incluir tudo:

```text
Contexto: bugfix no workspace <nome>. Stack: <api/web/outro>.
Sintoma: …
Reprodução: …
Evidência: paths, trechos, AGENT/spec.
Restrições: read-only; sem refactor amplo; respeitar AGENT/overlay.
Entregar:
  1. Hipóteses ordenadas + evidência de cada.
  2. Nível de teste RED (ou «nenhum — IaC» se overlay).
  3. Patch mínimo (arquivo + ideia).
  4. Riscos e o que NÃO mexer.
```

## 3. Validar antes de agir

Sugestão de sub-agente ≠ veredito. Verificar no código. Divergência vs AGENT/overlay → decidir e **registar**.
