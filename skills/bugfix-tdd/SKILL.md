---
name: bugfix-tdd
description: >-
  Use when the user reports a bug, production/dev error, regression, broken
  test, inconclusive diagnosis, user stuck on loading/timeout/OAuth, asks for
  a TDD bugfix, or names bugfix-tdd. Detects workspace overlay (Gate 0); does
  not assume a specific monorepo.
metadata:
  domain: engineering
  workflow: bugfix
---

## User Input

```text
$ARGUMENTS
```

Tratar como sintoma, stack, curl, screenshot ou módulo se não estiver vazio.

**Primeiro:** ler [detect.md](detect.md) (Gate 0) e o overlay se existir.
Harness: [adapters.md](adapters.md). Instalação: [INSTALL.md](INSTALL.md).

Canónico: `{engine_root}/skills/bugfix-tdd/` (clone AKP). Não usa corpus
por omissão. **Post-mortem é sob demanda**: ao fechar o ciclo, **perguntar**
se o usuário quer gerar ([templates/postmortem.md](templates/postmortem.md))
e, se confirmado, gravar na pasta AKP do projeto (`{context_root}/docs/bugfix-postmortems/`),
**nunca** em `{engine_root}`.

## Princípios (não negociáveis)

1. **Causa raiz antes do patch** — não corrigir sintoma sem entender porquê.
2. **Domínio antes do código** — AGENT/specs/overlay dos módulos tocados.
3. **Gate de stack antes do fix** — skill da stack tocada **antes** de escrever código.
4. **Consulta crítica** — sub-agente read-only (ou o equivalente do harness); validar no código.
5. **TDD** — teste que reproduz o defeito **antes** da correção; ver falhar; mínimo para passar. Skip **só** IaC/dashboard sem runner se Gate 0 autorizar.
6. **Garantia proporcional** — unit/integração no fix; E2E só fluxo visível/crítico. Nunca «100%».
7. **Língua** — overlay / docs do repo / língua do usuário. Não misturar copy de outro produto.
8. **Produção read-only** — sem writes em datastores de prod salvo o operador pedir.
9. **Hipótese ≠ diagnóstico** — classificar confiança. [evidence-diagnosis.md](evidence-diagnosis.md).
10. **Diagnosticabilidade** — etapa invisível **é** bug técnico. [observability-consult.md](observability-consult.md).
11. **UX** — «o que acontece se esta operação nunca retornar?»
12. **Separar trabalhos** — correção vs mitigação vs observabilidade; não mascarar.
13. **tsc/lint/review bots** — seguir Gate 0 / overlay. Default: respeitar restrições do overlay para o operador; testes ficam com o agente.

```
Reproduzir → evidências → hipóteses → validar → observabilidade →
teste RED → correção/mitigação → UX/timeout → testes do cenário
```

Skills auxiliares (se disponíveis no agente): depuração sistemática, TDD e verificação antes de concluir.

---

## Checklist

```
Fase 0 — Triagem
- [ ] Sintoma reproduzível
- [ ] Gate 0 feito (overlay, packages, runner, hosting)
- [ ] Até 5 perguntas se a intenção de produto impedir o fix

Fase 1 — Contexto
- [ ] AGENT/specs dos módulos tocados
- [ ] Reviewers de domínio se o overlay os exigir

Fase 1.5 — Stack + consulta
- [ ] Skill(s) de stack lidas (1–4 arquivos de referência da stack tocada)
- [ ] Consulta crítica read-only; hipóteses validadas no código

Fase 1.6 — Confiança + UX
- [ ] confirmada | provável | inconclusiva
- [ ] Inconclusivo / etapa invisível → observabilidade
- [ ] Usuário não fica preso indefinidamente

Fase 2 — TDD
- [ ] Nível mais baixo que reproduz; RED observado; GREEN mínimo
- [ ] ou skip IaC justificado no Gate 0

Fase 3 — Fecho
- [ ] code-review + anti-patterns das skills tocadas (se existirem)
- [ ] CHANGELOG se o overlay exigir
- [ ] AGENT só se invariante/fluxo/contrato mudou

Fase 3.5 — E2E
- [ ] Avaliado; criado/estendido ou skip justificado

Fase 4 — Projeto + post-mortem (sob demanda)
- [ ] Projeto nomeado (overlay / contexto / repo / pergunta)
- [ ] Perguntar ao usuário se deseja gerar post-mortem (se sim: `{context_root}/docs/bugfix-postmortems/`)
```

---

## Fase 1 — Contexto

Ver [agent-discovery.md](agent-discovery.md). Reproduzir com a condição **mínima** (request, UI, tenant, campo omitido). Logs de prod: procedimento do overlay.

Se o sintoma envolver fluxo entre serviços (evento, fila, chamada HTTP entre apps) **e** o projeto tiver contexto AKP registrado, consultar `akp-knowledge` (`flow --id svc:<app>`) antes de varrer outros repos; sem contexto registrado, seguir normalmente sem corpus.

Perguntar (máx. 5) só se AGENT/spec/código **não** fecharem o comportamento, o dono do fix ou o tipo de teste.

---

## Fase 1.5 / 1.6

[stack-consult.md](stack-consult.md) · [evidence-diagnosis.md](evidence-diagnosis.md)

| Classificação | Ação |
|---------------|--------|
| Confirmada | TDD da correção |
| Provável | Não tratar como fato; observabilidade/mitigação rotulada |
| Inconclusiva | Não encerrar; consulta de observabilidade |

---

## Fase 2 — TDD

```
NENHUMA CORREÇÃO DE APP SEM TESTE FALHANDO ANTES
```

Se já escreveu o fix: reverter, RED, reaplicar o mínimo.

**Delegação opcional (`role: tdd`):** se uma skill de TDD estiver instalada no
agente (ver `{engine_root}/skills/recommended.yml`, ex.: `tdd`), delegar a ela
**somente** a mecânica **RED → GREEN → REFACTOR** desta fase. Fronteira:
`bugfix-tdd` continua dono de triagem, evidência/confiança, observabilidade,
UX, E2E e post-mortem. Se não estiver instalada, seguir o protocolo mínimo
abaixo (não bloquear nem instalar sem pedido).

[testing-matrix.md](testing-matrix.md). Comando = Gate 0.

**RED** — um comportamento, nome de produto. Confirmar que falha pela razão certa.

**GREEN** — causa confirmada, ou só observabilidade/mitigação rotulada.

**REFACTOR** — só com verdes; sem mudar comportamento.

---

## Fase 3 — Fecho

Aceite: teste (ou skip IaC) cobre o cenário; stack review sem o agente inventar `tsc`/`lint` se o overlay os reservar ao operador; changelog/AGENT conforme overlay. Depois: Fase 3.5 e **Fase 4** (projeto + post-mortem).

---

## Fase 3.5 — E2E

| Natureza | E2E? |
|----------|------|
| Fluxo crítico (pagamento, auth, booking, messaging) | **Sim** default; skip exige justificativa |
| UI do operador, não crítico | Sim se já há suite ou risco alto |
| API-only / helper sem browser | Não — skip justificado |
| Só IaC/dashboard | Não |
| Componente isolado | Não E2E — runner de componente do repo |

---

## Fase 4 — Projeto + post-mortem (sob demanda)

### Projeto

Nome canónico (slug). Resolver nesta ordem; **parar e perguntar** se vazio:

1. Overlay `project:`
2. Contexto AKP (`~/.akp/config.yml` / profile) se o repo alvo estiver ligado
3. Basename do repo git (só se for um slug reconhecível, não `backend`/`api`)
4. Perguntar ao operador

Não inventar `cerc` nem outro produto. Um ticket (`DEP-1234`) **não** é o
projeto.

### Post-mortem (somente se solicitado)

**Não** gerar post-mortem automaticamente. Ao concluir o ciclo, **perguntar
ao usuário** se deseja gerar o post-mortem (salvo se ele já tiver pedido
explicitamente).

Se o usuário confirmar, gravar na **pasta AKP do projeto apontado** — **nunca**
no repositório do engine (`{engine_root}`):

```
{context_root}/docs/bugfix-postmortems/YYYY-MM-DD-HH-mm-<slug>.md
```

Resolução de `{context_root}`:
1. Contexto correspondente ao `<projeto>` em `~/.akp/config.yml` (`contexts[].context_root`)
2. Se não estiver registrado em `~/.akp/config.yml`: perguntar ao usuário o caminho do contexto AKP do projeto (ex.: `~/projects/context/<projeto>`) antes de gravar

Fuso: America/Sao_Paulo. Ler [templates/postmortem.md](templates/postmortem.md)
e preencher. Um arquivo por ocorrência. Sem PII/secrets.

---

## Resposta ao usuário

```markdown
## Projeto
<slug>

## Post-mortem
`{context_root}/docs/bugfix-postmortems/<ficheiro>` | não solicitado (perguntar ao usuário se deseja gerar)

## Diagnóstico
- Classificação: confirmada | provável | inconclusiva
- Causa raiz / hipótese: [nunca hipótese como fato]
- Evidências que confirmam / refutam:
- Evidências em falta:

## Stack + consulta
- Stack(s) / skill(s):
- Overlay: [path ou nenhum]
- Sub-agente: [sugeriu · validado/descartado]
- Observabilidade: [STATUS ou skip — causa confirmada]

## Reprodução
[passos ou request mínimo]

## TDD
- Teste: `path` — assert; RED / GREEN
- Âmbito: correção | mitigação | observabilidade
- **ou** Skip IaC justificado

## UX / async
- Timeout / cancel / retry:
- Usuário preso indefinidamente? [não / sim → gap]

## Garantia E2E
- criado/estendido **ou** skip justificado

## Validação
[testes corridos · o que ficou para o operador]

## Notas
[trade-offs, risco residual; nunca «100%»]
```

---

## Anti-padrões

- Fix sem AGENT/overlay do módulo
- Teste que já passava; mock que não exercita o caminho
- Skip TDD em app porque «não é código» (excepto IaC autorizado)
- Hipótese como fato; encerrar inconclusivo sem observabilidade
- Mascarar mitigação como causa raiz
- Inventar paths/comandos de outro repo
- E2E em API-only **ou** silêncio em fluxo crítico
- Prometer 100%; logar secrets/PII
- Correr tsc/lint/validation/review-bot contra o overlay
- Aceitar sub-agente sem validar no código
- Fechar sem nome de projeto
- Gerar post-mortem sem perguntar / sem solicitação do usuário
- Gravar post-mortem no engine (`{engine_root}`) em vez da pasta AKP do projeto (`{context_root}`)
- Inventar o slug do projeto
- Colar secrets/PII no post-mortem

## Recursos

- [detect.md](detect.md) · [adapters.md](adapters.md) · [INSTALL.md](INSTALL.md)
- [stack-consult.md](stack-consult.md) · [testing-matrix.md](testing-matrix.md)
- [agent-discovery.md](agent-discovery.md) · [evidence-diagnosis.md](evidence-diagnosis.md)
- [observability-consult.md](observability-consult.md)
- [changelog-module-template.md](changelog-module-template.md)
- [templates/postmortem.md](templates/postmortem.md)
- [templates/overlay.md](templates/overlay.md)
