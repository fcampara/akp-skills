# Fluxo como máquina de estados

Status: rascunho (2026-12-17). Decisão de produto do dono do AKP.

`flows/` é a máquina de estados da demanda. O agente solo (`using-akp`) e o time (OpenBot) executam o mesmo estado, com o mesmo dono e o mesmo critério de saída. Produção continua em `policies.human_approval`.

Este desenho não substitui o spec de time e boot (`2026-12-16-akp-produto-time-e-boot-openbot-design.md`). Papel genérico no engine, especificidade no contexto, e OpenBot como único harness de time continuam valendo.

## Bloco

Cada passo de `flows/feature.md`, `flows/bug.md` e `flows/qa-fail.md` tem um bloco YAML dentro de um fence. O parser trata como bloco todo fence que contém a chave `estado`.

```yaml
estado: feature.contract
dono: tech-lead
skill: akp-knowledge
momento_entra: refinement_done | qa_failed
momento_sai: não move | ready_for_dev
entra: TASKS.md entregue, com critérios de aceite e a linha Gatilhos técnicos
sai: contrato escrito em AGENT.md ou DOCS.md; sem gatilho, mover para ready_for_dev; com gatilho, não mover a coluna
próximo: feature.plan_review | feature.dev
```

- `estado` é id do pipeline (`feature.contract`). Não reutiliza o id de `flows/moments.yml`.
- `dono` é um id de `roles/team.yml`, ou `humano` só em `feature.prod`.
- `skill` é uma skill core que `skills/catalog.yml` atribui a esse dono, ou `nenhuma`.
- `momento_entra` e `momento_sai` são um ou mais tokens separados por ` | `. Cada token é um id de `flows/moments.yml` ou `não move`.
- `entra` e `sai` são a frase que o agente executa. A condição da bifurcação mora aí. O teste não avalia a condição.
- `próximo` lista ids de estado separados por ` | `, ou `fim`.

O mermaid do mesmo arquivo usa o id do estado como rótulo do nó (`feature.dev`). Destino em outro arquivo não precisa aparecer no desenho.

`blocked` não é estado. Qualquer passo grava esse momento e para.

## Quem executa

Pedido novo de feature abre em `feature.refine`. Erro sem causa escrita abre em `bug.hunt`. QA que reprova abre em `qa-fail.report`.

Retomada de card lê `etapa` no quadro (`team.board_table`). O valor é o id do estado. Todo handoff grava a `etapa` do próximo estado antes de devolver o turno. O momento do tracker não escolhe o estado: depois do Approve o card segue em `in_review` enquanto integração e release não mudam a coluna.

`etapa` vazia: o executor pergunta uma vez qual estado e grava a `etapa`. Não usa o momento como palpite.

Atalhos, que ignoram a `etapa`:

- Causa de bug já escrita e `TASKS.md` presente → `feature.contract`. O primeiro ato move o tracker para `refinement_done` se ainda não estiver nele.
- Causa escrita sem atividade → `feature.refine`.
- FAIL do QA → `qa-fail.report`, e o QA grava `qa_failed`.

Solo: lê o bloco, carrega a `skill` quando não for `nenhuma`, cumpre `entra` e `sai`, grava a `etapa` do próximo. Para.

Time: o orquestrador manda ao `dono` o estado, o `entra`, o `sai` e o `próximo`. O campo `próximo` escolhe o destino. Fan-out só para trabalho independente dentro do estado (`flows/paralelismo.md`).

Bloco ausente, dono fora de `team.yml`, ou `sai` não cumprido: parar e dizer qual campo faltou. Não escolher outro papel.

Impedimento (acesso, ambiente, pessoa de fora): momento `blocked`. `etapa` permanece o estado que bloqueou. `proximo_passo` guarda o estado de retorno. O comentário do card leva o que impede, desde quando, o que destrava, e o id do momento anterior. Ao destravar, esse momento volta. Sem histórico no tracker, vale o id escrito no comentário.

## Review, git e catálogo

Um estado de review, um veredito. Eixos: Correção, Segurança, Spec, Integrações, Standards. Simplificação roda no mesmo estado, antes do veredito; achado que muda comportamento vira Correção. Revisão de IA é insumo (concordo, discordo, já coberto) e não aprova sozinha. No time, Correção vai ao `revisor-mudancas` e Segurança ao `revisor-seguranca` quando o gatilho de segurança existe. No solo, os mesmos eixos rodam na mesma sessão. `akp-review` passa a ser essa execução. Os eixos correctness, readability, architecture, security e performance saem da skill. O procedimento dos eixos mora na skill. O `ROLE.md` do reviewer guarda o fan-out e as travas.

Escrita de Git:

| Ação | Quem | Como |
|---|---|---|
| Branch de trabalho e commit local nela | dev da camada, no estado `feature.dev` | `git_guard.py` `resolve-work-branch`, `assert-not-base`, `sanitize-message` e `assert-message`. Sem carregar a skill `akp-git`. Sem push. Sem MR |
| Push, MR, merge, cherry-pick, branch de release | `release` | skill `akp-git` |
| Commit de CI ou infra | `devops` | skill `akp-git`, com o parecer do reviewer quando a trava do papel exige |

`git_guard.py` continua em `skills/akp-git/scripts/`. O dev usa o script. Não usa a skill, porque a description dela dispara em commit, push e PR.

Mensagem do commit local: PT-BR, subject com o porquê, corpo com o resumo, rodapé com o card pai quando o card pedir, sem trailer e sem menção a agente. `assert-message` já recusa atribuição de IA.

Catálogo e `ROLE.md` têm o mesmo conjunto de skills core por papel, nos dois sentidos. `*` expande para todos os papéis de `roles/team.yml`. Skill externa não entra no frontmatter. Skill `planned` não entra na igualdade. Skill core com `roles: []` não pode aparecer em `ROLE.md` nenhum.

| Skill | Papéis no catálogo e no ROLE |
|---|---|
| `using-akp` | `orquestrador`, `refinamento` |
| `akp-init` | `orquestrador` |
| `akp-config` | `orquestrador` |
| `akp-agent-md` | `orquestrador` |
| `akp-knowledge` | todos |
| `akp-analyse` | `bug-hunter`, `release`, `devops` |
| `akp-git` | `release`, `devops` |
| `akp-refine` | `refinamento` |
| `akp-implement` | `tech-lead`, `dev-backend`, `dev-frontend` |
| `akp-postman` | `qa` |
| `akp-review` | `reviewer` |
| `bugfix` | `bug-hunter` |
| `node-deps-upgrade` | nenhum (`roles: []`) |

`akp-init` entra no frontmatter do orquestrador. `akp-analyse` sai de orquestrador e reviewer. `akp-postman` sai do tech-lead. `bugfix` sai do tech-lead. `akp-git` sai de tech-lead, devs e reviewer.

## Estados

Bug e FAIL entram na feature. Não copiam os passos dela.

| Estado | Dono | Skill | Momento entra | Momento sai | Próximo |
|---|---|---|---|---|---|
| `bug.hunt` | bug-hunter | `bugfix` | não move | não move | `feature.refine` |
| `feature.refine` | refinamento | `akp-refine` | `refinement_started` | `refinement_done` | `feature.contract` |
| `feature.contract` | tech-lead | `akp-knowledge` | `refinement_done` \| `qa_failed` | `não move` \| `ready_for_dev` | `feature.plan_review` \| `feature.dev` |
| `feature.plan_review` | tech-lead | `akp-knowledge` | não move | `ready_for_dev` | `feature.dev` |
| `feature.dev` | tech-lead | `akp-implement` | `ready_for_dev` \| `dev_started` \| `review_rejected` | `awaiting_review` | `feature.review` |
| `feature.review` | reviewer | `akp-review` | `awaiting_review` \| `in_review` | `review_rejected` \| não move | `feature.integrate` \| `feature.dev` |
| `feature.integrate` | tech-lead | `akp-knowledge` | não move | não move | `feature.release` |
| `feature.release` | release | `akp-git` | não move | `awaiting_qa` | `feature.qa` |
| `feature.qa` | qa | `nenhuma` | `awaiting_qa` \| `in_validation` | `qa_failed` \| `ready_for_prod` | `feature.release_finish` \| `qa-fail.report` |
| `feature.release_finish` | release | `akp-git` | `ready_for_prod` | não move | `feature.prod` |
| `feature.prod` | humano | `nenhuma` | `in_production` | `done` | `fim` |
| `qa-fail.report` | qa | `nenhuma` | `qa_failed` | não move | `qa-fail.cause` |
| `qa-fail.cause` | bug-hunter | `bugfix` | não move | não move \| `blocked` | `feature.contract` \| `feature.refine` \| `feature.qa` |

Regras que a tabela não mostra sozinha:

- `feature.refine` começa com ok do humano, ou com dossiê que tem a seção "Por aplicação". Vindo de `qa-fail.cause`, o primeiro ato move o tracker para `refinement_started`. Sai com `TASKS.md`, critérios, a linha `Gatilhos técnicos:` e o workspace.
- `feature.contract` sai com contrato em `AGENT.md` ou `DOCS.md` e notas técnicas ao QA. Sem gatilho, `momento_sai` é `ready_for_dev`. Com gatilho, `não move`. Vindo de `qa_failed`, o primeiro ato move para `refinement_done`.
- `feature.plan_review` só existe com gatilho. Uma rodada. Bloqueante vira passo na Task. Fan-out: `revisor-mudancas` sempre; `revisor-seguranca` se o gatilho for de segurança. O reviewer de código fica de fora.
- `feature.dev`: o tech-lead reparte por repo; o dev da camada executa `akp-implement`. Ao abrir a branch, o momento vai para `dev_started`. Reentrada no `review_rejected` usa o mesmo estado. Sai com as Tasks feitas e commits só na branch de trabalho.
- `feature.review`: o primeiro ato move para `in_review`. Approve não move a coluna e a `etapa` passa a `feature.integrate`. Request changes grava `review_rejected` e volta a `feature.dev`.
- `feature.integrate` sai com a ordem de subida e um pedido só ao release.
- `feature.release` escolhe o caminho pelo `environments` do repo (com ou sem integração). Os dois caminhos ficam na prosa deste estado. Depois do merge, o corpus é atualizado (dev: código e contratos; devops: infra) antes de chamar o QA. Sai com o ambiente no ar.
- `feature.qa` sai com roteiro ponta a ponta e evidência. PASS vai a `feature.release_finish`. FAIL vai a `qa-fail.report`. Smoke HTTP usa `akp-postman`, que o catálogo já dá ao `qa`. A saída do estado não exige collection.
- `feature.release_finish` sai com a branch de release por repo (só os commits do card, PR Draft para a base) e o comentário final único no card do topo.
- `feature.prod` não é executado por agente.
- `bug.hunt` sai com o dossiê em `{paths.shared}/bugs/<id>/` nas seções Sintoma, Causa raiz, Por aplicação, Linha do tempo, O que fazer, Critérios de aceite, Não confirmado.
- `qa-fail.cause`: código → `feature.contract`; critério de aceite errado → `feature.refine`; ambiente ou massa → `blocked` e, ao destravar, `feature.qa`.

## using-akp

Demanda de card não tem rota própria na tabela. O texto manda abrir o fluxo e executar o estado.

Gatilho de sessão, fora da máquina:

- `akp-init`, `akp-config`
- `akp-analyse` quando o pedido é documentar um sistema, sem card
- `akp-postman` quando o pedido é collection fora de um estado
- `node-deps-upgrade`

`akp-implement` deixa de exigir a skill `akp-git` como portão 0. O estado `feature.dev` manda chamar `git_guard.py` para a branch e para o commit local.

## Testes

`scripts/tests/test_flow_states.py`:

- Lê os fences com `estado` em `flows/feature.md`, `flows/bug.md` e `flows/qa-fail.md`.
- Exige as oito chaves do bloco.
- `dono` em `roles/team.yml`, ou `humano` só em `feature.prod`.
- `skill` é `nenhuma` ou skill core atribuída ao dono. `feature.dev` passa porque o tech-lead tem `akp-implement`.
- Cada token de momento existe em `flows/moments.yml` ou é `não move`.
- Cada id de `próximo` existe como `estado`, ou é `fim`.
- No mermaid do mesmo arquivo, o id de cada estado daquele arquivo aparece como texto.

O teste não simula condição, não chama agente e não fala com OpenBot.

`scripts/tests/test_catalog.py` passa a falhar também quando o catálogo entrega skill core a um papel e o `ROLE.md` não lista essa skill. `roles: []` é válido. Skill com lista vazia que aparecer num `ROLE.md` falha.

## O que a implementação mexe

- `flows/feature.md`, `flows/bug.md`, `flows/qa-fail.md`: blocos, mermaid com ids, prosa de `entra`/`sai` que hoje se contradiz.
- `skills/using-akp/SKILL.md`: tabela de demanda vira ponteiro para o estado.
- `skills/akp-review/SKILL.md`: eixos e veredito deste spec.
- `skills/akp-implement/SKILL.md`: portão 0 deixa de carregar a skill `akp-git` e passa a citar `git_guard.py` e o commit local sem push.
- `skills/catalog.yml`: tabela de papéis deste spec.
- `roles/*/ROLE.md`: frontmatter de skills igual ao catálogo. Sai a frase que repete o que o bloco já diz: o que entregar, para quem entregar, qual momento mover. Fica a frase que é trava (nunca / só humano) ou ponteiro para profile, standards ou fan-out interno.
- `scripts/tests/test_catalog.py` e `scripts/tests/test_flow_states.py`.
- `AGENTS.md`: a frase que diz que o teste do catálogo só cobre um sentido passa a descrever os dois sentidos.

## Fora do escopo

- Gerar markdown a partir de YAML.
- Boot do OpenBot e regravação dos agentes já criados.
- Tirar `akp-tracker-status` e `akp-bug-report` de `planned`.
- Novo id em `flows/moments.yml`.
- Nova coluna no quadro.
- Agente executando produção.
