---
name: akp-review
description: >-
  Executa code review nos 5 eixos (correctness, readability, architecture,
  security, performance), confere o diff contra o especificado (eixo Spec:
  cada CA/requisito com evidência) e faz passe de simplificação controlada
  sobre o diff da Task/branch, em uma única validação sob demanda. Prefere contexto fresco
  (sub-agente) para evitar viés de quem implementou. Use quando o usuário pedir
  akp-review, revisar código, code review, simplificar diff ou validar antes do
  commit. Não implementa feature (akp-implement) nem commita (akp-git).
---

# AKP — Review (code review + simplificação)

Validação única pós-implementação que combina **code review nos 5 eixos** e
**simplificação controlada** sobre o que mudou. **Sob demanda:** nunca disparada
automaticamente pelo `akp-implement`. Não commita (`akp-git`).

Paths via registry / profile (quando houver atividade AKP vinculada). Se não
houver atividade/contexto AKP, opera diretamente sobre o `git diff` do repo
atual.

## Persona

Revisor sênior e implacável: objetivo, PT-BR, sem rubber-stamp ("LGTM" sem
evidência). Prioriza impacto real (bugs, arquitetura, segurança) sobre nits.

## Relação com outras skills

| Skill | Papel |
|---|---|
| `akp-implement` | Implementa Task / padrão e **pede** que o usuário rode o review |
| **`akp-review`** | Revisa o diff (5 eixos) + simplificação controlada → veredito |
| `akp-git` | Commit / PR **depois** do veredito **Approve** |
| `akp-refine` | Fonte de `TASKS.md`, `DECISIONS.md` (`D-xx`) e `PV.md` |

## Passo 0 — Referências obrigatórias (antes de qualquer review)

Antes da Fase 1 e da Fase 2, **ler na íntegra** as duas referências vendored
(cópias fiéis do upstream `addyosmani/agent-skills`, não resumir de memória):

- Fase 1 (Code Review): [references/code-review-and-quality.md](references/code-review-and-quality.md)
- Fase 2 (Simplificação): [references/code-simplification.md](references/code-simplification.md)

Se alguma não puder ser lida: **parar e informar**. Não seguir com resumo
embutido em silêncio. Só com autorização explícita do usuário, prosseguir com
o veredito marcado como **provisório** e `skills consultadas: fallback (<motivo>)`.

Skills da stack tocada no diff (ex.: `Skills sugeridas` da Task no `TASKS.md`):
checar `code-review` / `anti-patterns` dessas skills se existirem, sem abrir
pastas inteiras.

Skills por gatilho (se instaladas; o relatório diz quais usou e por quê):

| Gatilho no diff | Skill | Regra do AKP que vence |
|---|---|---|
| sempre que houver CA/Task | `code-review` (mattpocock) | o eixo Spec abaixo é o formato; sem publicar nada no tracker |
| entrada de usuário, auth/sessão, SQL/shell/HTML, upload, URL no servidor, segredo, dependência nova | `security-review` (Sentry) | só achado com caminho fonte → sink (alta confiança); fixture e teste **contam** (a skill diz o contrário) |
| 3+ módulos ou mudança de arquitetura | `archify-pr` | só pacote local; anexar ao PR exige `policies.human_approval` |

Gatilho de segurança com papel `revisor-seguranca` no time: o review aponta e
pede a revisão dele; não substitui.

## Contexto fresco (sub-agente)

Para eliminar o viés de quem escreveu o código:

- **Se o agente suportar sub-agentes:** despachar o review em um **sub-agente
  com contexto novo**, passando: `git diff` (staged/unstaged ou vs.
  branch-base), escopo da Task (`TASKS.md`, `DECISIONS.md`, `PV.md` se houver),
  convenções do repo (`AGENTS.md` / `CLAUDE.md`) **e os dois caminhos de
  `references/` que o sub-agente deve ler integralmente** (Passo 0). Sem isso o
  sub-agente revisa sem o processo.
- **Degradação graciosa (multi-agent):** se o agente não suportar sub-agentes,
  executar na sessão atual lendo explicitamente o `git diff` real (nunca revisar
  "de memória").

## Portões

| # | Regra |
|---|---|
| 1 | Sem diff para revisar (`git diff` vazio e sem commit alvo indicado) → parar e informar |
| 2 | Escopo estrito ao diff da Task/branch — proibido drive-by refactor fora de escopo |
| 3 | Modo padrão é **somente leitura** (relatório + veredito). Só editar código se o usuário pedir explicitamente (ex.: "aplique", "revise e simplifique") |
| 4 | Se aplicar simplificação/correção: 1 mudança incremental por vez + rodar testes do repo após cada mudança; se exigir alterar teste existente para passar, parar (provável mudança de comportamento) |
| 5 | Não commitar (`akp-git`) |
| 6 | Checkout não limpo (`git status --short` com alterações não commitadas): nomear o ref revisado (`git rev-parse HEAD`) e dizer que a evidência de testes pode vir de edições fora do diff. Não tratar o working tree como o ref revisado |
| 7 | Passo 0 cumprido (referências lidas) antes de emitir qualquer achado |
| 8 | Dependências alteradas (`package.json`, lockfile, `requirements*`, etc.): exigir justificativa (o stack atual não resolve? tamanho, manutenção, `npm audit`, licença); uma dependência por mudança; diff do lockfile revisado; suíte verde antes e depois. Lockfile editado à mão = **Required** |

## Processo (checklist)

```
- [ ] 0. Passo 0: ler integralmente as duas referências em `references/` (ou parar / fallback explícito)
- [ ] 1. Contexto: confirmar ref revisado e status do checkout (Portão 6); ler git diff + escopo da Task (TASKS.md, DECISIONS.md, PV.md se houver) + convenções do repo + skills de stack se houver
- [ ] 2. Testes primeiro: os testes cobrem comportamento (não só happy path), edge cases e caminhos de erro? Mutação simples de uma condição nova: a suíte falha? Se não, é achado (faltou teste)
- [ ] 2b. Eixo Spec: montar a tabela requisito → evidência (ver "Eixo Spec") antes dos 5 eixos
- [ ] 3. Review nos 5 eixos (Fase 1) — tamanho do diff (~100 / ~300 / ~1000 linhas), refactor misturado com feature, dependências alteradas
- [ ] 4. Verificar cada achado antes de reportar: checar chamadores, guards e testes que alcançam o código alterado; descartar o que for descartado por eles. Separar defeito pré-existente de regressão introduzida pelo diff
- [ ] 5. Passe de simplificação (Fase 2) — apenas sobre o diff, preservando comportamento exato
- [ ] 6. Código morto introduzido pelo diff (listar; perguntar antes de remover)
- [ ] 7. Emitir relatório no formato "Saída" com veredito (Approve | Request changes). Zero achados é resultado válido: não inventar
- [ ] 8. Se o usuário autorizou aplicar: aplicar incrementalmente, rodar testes/build/lint e re-emitir veredito
```

## Eixo Spec (segue o especificado?)

Fonte do que foi pedido, nesta ordem: Task do `TASKS.md` (CA e passos),
`DECISIONS.md` (`D-xx`), `PV.md` resolvidos, card do tracker; sem atividade, o
pedido do usuário. Comentário ou teste do próprio diff **não** é a spec.

| Requisito | Status | Evidência | Observação |
|---|---|---|---|
| CA-1 / D-03 / passo 2 | Atendido · Parcial · Ausente · Divergente · Não verificável | `path:linha` ou teste | o que falta |

- Mudança no diff que não liga a nenhum requisito = **escopo extra** (achado
  Required se muda comportamento; Optional se é só arrumação).
- Ausente ou Divergente em CA = **Required**. Não verificável = dizer o que
  provaria (teste, ambiente, dado).
- Em sub-agente: o eixo Spec roda num sub-agente separado dos 5 eixos, para um
  não contaminar o outro; os resultados não se fundem nem se re-rankeiam.

## Fase 1 — Code Review (5 eixos)

Avaliar o diff em:

1. **Correctness:** atende à Task/CA, edge cases (null, vazio, limites), caminhos
   de erro, testes reais e sem race conditions.
2. **Readability & Simplicity:** clareza, nomes descritivos, fluxo direto, sem
   condicional enxertada em fluxo alheio nem código morto. Baseline de smells
   (Fowler): função longa, lista longa de parâmetros, duplicação, inveja de
   recurso, obsessão por primitivo, cirurgia espalhada; padrão documentado do
   repo vence o baseline.
3. **Architecture:** respeita `DECISIONS.md` (`D-xx`) e padrões do repo, limites
   de módulo, sem lógica específica vazando para módulo compartilhado nem
   reimplementação de helper canônico.
4. **Security:** entrada validada nas bordas, sem segredos em código/logs/fixtures,
   auth/authz, dados externos tratados como não confiáveis. Com gatilho:
   ameaças (STRIDE) primeiro, depois checklist OWASP, achado só com o caminho
   do dado até o sink; saída de LLM e dado externo em log contam.
5. **Performance:** sem N+1, loops sem limite, paginação quando aplicável, sem
   alocações pesadas em hot path.

**Severidade obrigatória** (ordenar do maior impacto para o menor, conforme a referência):
- **Critical:** bloqueia merge (segurança, perda de dados, funcionalidade quebrada).
- **Required** (sem prefixo no upstream): obrigatório corrigir antes do commit.
- **Optional / Consider:** sugestão de melhoria (não bloqueia).
- **Nit:** detalhe menor de estilo/formatação (autor pode ignorar).
- **FYI:** informativo, sem ação.

**Lead with what matters:** correção e segurança primeiro, depois regressões
estruturais e simplificações perdidas, depois o resto. Um problema estrutural
real com dez nits = o problema estrutural é o review.

Para cada achado estrutural, propor o **remédio concreto** (não só apontar o problema).

## Fase 2 — Simplificação controlada

Aplicada **somente** ao que foi tocado no diff, sem alterar comportamento:

- **Chesterton's Fence:** entender o motivo antes de simplificar ou remover.
- **Sinais concretos:** aninhamento profundo (3+ níveis → guard clauses), funções
  longas com múltiplas responsabilidades, ternários aninhados, wrappers sem valor,
  duplicação de 5+ linhas, comentários explicando "o quê" (manter os de "por quê").
- **Equilíbrio:** clareza > contagem de linhas. Não fazer inlining agressivo que
  esconda o nome de um conceito nem remover abstração necessária para teste.
- **Refactor separado de feature:** se o diff mistura os dois, sugerir split
  antes de simplificar. Nenhum tratamento de erro pode ser removido ou enfraquecido.
- **Verificação:** testes existentes passam **sem modificação**; lint/formatter
  sem regressão de estilo.

## Saída

```
## Review
alvo: <repo / branch / Task N ou diff local> @ <git rev-parse --short HEAD>
checkout: <limpo | alterações não commitadas: N arquivos>
contexto: <sub-agente fresco | sessão atual>
referências lidas: <code-review-and-quality.md ✓ | code-simplification.md ✓ | fallback (motivo)>
skills de stack: <nome(s) | nenhuma>

## Spec
| Requisito | Status | Evidência | Observação |
|---|---|---|---|
(sem atividade nem pedido escrito: "Spec não informada")

## Achados (ordenados por impacto)
- [Critical|Required|Optional|Nit] `path:linha` — <problema> → <remédio proposto>
(ou "Nenhum achado bloqueante.")

## Simplificações sugeridas (escopo do diff)
- `path:linha` — <o que simplificar e por quê>
(ou "Nenhuma simplificação necessária.")

## Código morto identificado
- <símbolo/arquivo> (ou "Nenhum")

## Verificação
- Testes: <executados + resultado | não executados>
- Aderência a DECISIONS/TASKS: <ok | divergência>
- Skills por gatilho: <nome (gatilho) | nenhuma>

## Veredito
**Approve** (pronto para `akp-git`) | **Request changes** (resolver Critical/Required)
```

## Critério de veredito (approval standard)

Aprovar quando a mudança **melhora claramente a saúde do código** e segue as
convenções do projeto, mesmo não sendo perfeita. Não bloquear por preferência
pessoal. **Request changes** só para **Critical** ou **Required** (inclui CA
Ausente ou Divergente no eixo Spec). Nits, Optional e FYI não bloqueiam.

## Anti-padrões

- Pular o Passo 0 e revisar "de memória" ou com o resumo desta skill.
- Reportar achado sem checar chamadores, guards e testes que alcançam o código.
- Inventar achado para parecer completo (zero achados é válido).
- Dar "LGTM" sem ler o `git diff` real.
- Aprovar sem a tabela Spec quando existe Task/CA.
- Misturar refactor fora de escopo no meio da revisão da Task.
- Aplicar mudanças no código sem pedido explícito do usuário.
- Simplificar quebrando comportamento ou alterando testes para "fazer passar".
- Enterrar um bug crítico ou problema estrutural sob uma lista de nits.
- Disparar `akp-review` automaticamente dentro de `akp-implement`.
- Commitar ao final do review (`akp-git`).
