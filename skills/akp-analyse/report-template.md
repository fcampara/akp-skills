# Template do relatório — análise completa

Template **genérico** da skill `akp-analyse`. Se o contexto tiver
`.akp/playbooks/report-template.md`, **use o playbook** (este arquivo é fallback).

Gravar em:

`{context_root}/{paths.knowledge}/analyses/<app>.md`

(`paths.knowledge` default: `docs/architecture`)

## Regras (obrigatórias)

1. **Nunca invente.** Diferencie: Confirmado pelo código | Inferido | Não encontrado.
2. Confiança: 🟢 Alto | 🟡 Médio | 🔴 Baixo — playbook `evidence.md` se existir.
3. Seção sem evidência após busca → **omitir** o subtítulo **ou** uma linha
   `Não encontrado.` — **proibido** preencher com checklist genérico.
4. **Núcleo:** mapa de fluxo (quem chama → para onde envia). Sem isso o relatório
   está incompleto. Protocolo extra: playbook `flow-mapping.md` se existir.
5. Cite arquivo, símbolo e linha quando possível.
6. Idioma: PT-BR (ou `profile.language`). Não alterar código da app.
7. **Sem `related:`** no frontmatter — aresta
   `analysis:<app> documents svc|lib:<app>` vai em `{knowledge}/graph/edges.yaml`.

## Cabeçalho obrigatório

```markdown
---
id: analysis:<app>
type: analysis
label: <app> — análise técnica
status: draft | active
confidence: inferred | validated
sources: []
generated_by: akp-analyse
updated: <YYYY-MM-DD>
analyzed_commit: <sha completo de `git rev-parse <ref>` no momento da análise>
analyzed_ref: <ref analisado, ex.: main | origin/DEPLOY_PROD>
---

# Análise técnica — <app>

> Gerado pela skill `akp-analyse`. Não altera código da aplicação.
> Legenda: Confirmado pelo código | Inferido | Não encontrado · 🟢 Alto | 🟡 Médio | 🔴 Baixo

## Metadados
- Repo local: `{repos_root}/<app>/`
- Repo URL: <via `git remote -v`>
- Ambiente de referência: <stg|int|prd|…>
- Foco: <app inteira | rota/capacidade X>
- kind / tags: <frontend + monorepo, …>
- runtime: <k8s|gke|eks|local|n/a>
- Namespace K8s: <`deploy_namespace` do manifest do env de referência | n/a>
- deploy_env / charts_path: <qa + kubernetes/ | n/a>
- Data: <YYYY-MM-DD>
- Contexto AKP: <profile.context>
```

`deploy_namespace` também vai no frontmatter da ficha `services/<app>.md`
(`deploy_namespace:`, `deploy_env:`, `runtime:`). Sem isso o retrieve/canvas
não expõem o namespace para Datadog/kubectl. README **não** prevalece sobre
`kubernetes/*.yaml` / Helm.

Em cada capítulo: evidências, tipo do achado, confiança.

---

## 1. Resumo executivo

Em poucas linhas:

- Objetivo da aplicação
- Problema que resolve
- Quem utiliza (sistemas / papéis)
- Fluxo principal (1–2 frases)

Confiança geral: 🟢|🟡|🔴

---

## 2. Stack / tecnologias

Tabela só com o que existir no repo:

| Tecnologia | Finalidade | Onde / evidência |

Cobrir o encontrado entre: runtime/linguagem, frameworks, banco/ORM, cloud/deploy,
mensageria, cache, monitoramento, testes, build, container, CI, libs internas.

---

## 3. Arquitetura e estrutura

- Padrão observado (Event Driven, Layered, Hexagonal, …) **com evidências** — senão: `Não classificado.`
- `kind` (obrigatório): `frontend` | `bff` | `api` | `worker` | `lib` | `proxy` — evidência no manifest/código
- Tags estruturais: `monorepo` / `submodules` / framework (`nextjs`, …) se couber
- Topologia: workspaces, `.gitmodules`, `apps/`, `packages/`, `legacy/` — 1 linha cada agrupamento
- Tipo legado (só se playbook): HTTP API | worker/mensageria | feeder | lib | proxy | outro
- Árvore dos diretórios que importam — 1 linha de responsabilidade cada

---

## 4. Módulos da aplicação

Para cada módulo **real** encontrado:

| Campo | Conteúdo |
|---|---|
| Objetivo | |
| Responsabilidades | |
| Principais arquivos | |
| Dependências | |
| Fluxo interno | |

---

## 5. Mapa de fluxo (núcleo)

**Obrigatório.** Playbook `flow-mapping.md` se existir.

### 5.1 Diagrama textual (ponta a ponta)

```
Publisher / cliente
  → entrada (HTTP | tópico | cron)
    → handler / controller
      → saídas (mensageria / HTTP / DB / …)
```

### 5.2 Tabela de rotas / capacidades

| Rota / capacidade | Entrada | Binding (se playbook de mensageria) | Destino | Handler | Saídas | Confiança |
|---|---|---|---|---|---|---|---|

### 5.3 Saídas agregadas

Tópicos publicados, endpoints HTTP, databases.

### 5.4 Lacunas de fluxo

IaC não clonado, tópico ausente, publisher sem evidência, sub órfã, handler sem
binding — perguntas explícitas. Relacionar `deploy_platform` + `infra_repo` na
ficha se o playbook `iac.md` existir.

Se o retrieve/vizinho **já** documenta o fato (ex. nginx `/p` → este svc),
**não** deixar "Não encontrado neste repo". Citar `analysis:<vizinho>` e a aresta.

Client HTTP cujo **host** não está no git: ainda assim cruzar o path com
`apis/` do corpus (checklist `2d`). Sem ficha = lacuna crítica com o path.

### 5.5 Exposição HTTP / frontend

Route Handlers Next / Express no **mesmo** processo: listar aqui e na ficha do
`svc`. Só SSR ou health: **não** criar `api:<app>` nem aresta `owns`.

**BFF-proxy** (handlers que fazem proxy HTTP para outro `svc`/`api`/
`external_system`, com kind `frontend`/`bff` ou `api:<app>` já no corpus):
`svc` `owns` `api:<app>` e as `integrates_with` de saída saem do `api:`
(regra "BFF-proxy" do `SKILL.md`). Sem isso o canvas isola o `svc`.

Pack do contexto injeta protocolo extra (`report-section.md`). Sem pack: não
inventar proxy/HPA de outra nuvem.

---

## 6. Fluxo das requisições (HTTP / pull)

Como uma entrada percorre o sistema (middleware, auth, filtros, interceptors se existirem).

---

## 7. Fluxos principais de negócio

Casos de uso **descobertos no código** (não inventar lista genérica).

Para cada um:

| Campo | Conteúdo |
|---|---|
| Objetivo | |
| Entradas | |
| Saídas | |
| Dependências | |
| Banco / externos | |
| Evidência | arquivo / símbolo |

---

## 7.5 Dicionário / enums (domínio)

Playbook `enums-mapping.md`. **Omitir** se o playbook não existir ou a app não
mexer em status/tipos fechados.

---

## 7.6 Erros / códigos de domínio

Pack do contexto injeta o protocolo (`report-section.md`). Sem pack: omitir.

---

## 8. Banco de dados

Só o encontrado: produto, ORM/ODM, schemas/entidades, relacionamentos, índices,
constraints, migrations/seeds.

---

## 9. Dependências externas

### 9.1 Serviços / libs / cloud

| Dependência | Tipo | Finalidade | Onde / evidência |

### 9.2 APIs HTTP consumidas (outros processos)

Só destinos **fora** deste deploy. `pages/api` / `app/api` do próprio Next
ficam no §5.5, não nesta tabela.

| Endpoint / client | Método | Objetivo | Auth | Timeout / retry (se houver) | Evidência |

### 9.3 Grafo textual de dependências

```
App
  → Dep A
  → Dep B
```

---

## 10. Autenticação e autorização

Só se houver evidência no código/Helm. Senão: omitir ou `Não encontrado.`

---

## 11. Configurações

Variáveis de ambiente / secrets refs **encontradas**, agrupadas. Sem dump de
valores secretos.

---

## 12. Inicialização da aplicação

Ordem de boot se observável em `main` / setup.

---

## 13. Comunicação entre módulos

Dependências internas e acoplamentos relevantes.

---

## 14. Eventos e mensageria

Consumers, publishers, cron, queues **encontrados**. A tabela do §5 é a fonte;
aqui detalhar payloads/contratos se evidência existir.

---

## 15. Cache

Só se existir: onde e para quê.

---

## 16. Observabilidade

Logs, tracing, metrics, health — **só o encontrado**.

---

## 17. Segurança (evidência)

Somente achados reais. Não preencher checklist OWASP genérico.

---

## 18. Performance

Só com evidência.

---

## 19. Código morto e inconsistências

Handlers órfãos, deps sem uso, rotas no HPA sem handler, env Helm sem binding.

---

## 20. Riscos e dívida técnica

| Problema | Impacto | Prioridade | Evidência / recomendação |

---

## 21. Como adicionar uma nova funcionalidade

Passo a passo alinhado ao tipo da app (arquivos, rota/handler, banco, testes,
mensageria, IaC se o playbook existir).

---

## 22. Guia para um novo desenvolvedor (onboarding)

1. Arquivos para ler primeiro
2. Módulos / rotas críticas
3. Como rodar / testar (se documentado)
4. Dependências e fluxos que precisa conhecer

---

## 23. Mapa geral da aplicação

```
Sistema
├── …
└── …
```

---

## 24. Resumo final

- Objetivo
- Arquitetura (1 linha)
- Banco / mensageria
- Módulos / fluxos críticos
- Riscos principais
- Pontos fortes
- Pontos de atenção
- Lacunas abertas

---

## Apêndice — Lacunas / perguntas ao usuário

Tudo que ficou **Não encontrado** e bloqueia entendimento do fluxo.

---

## Apêndice — Divergências da reanálise

Só em reanálise. O corpo do relatório já segue o código atual; esta tabela
guarda o que mudou de sentido, para o dono do serviço conferir. Não entra
mudança só de redação.

| Data | Antes (relatório anterior) | Agora (código: arquivo:linha @ commit) | Tipo | Status |
|---|---|---|---|---|
| <YYYY-MM-DD> | <afirmação anterior> | <o que o código mostra> | contradição \| removido \| renomeado | pendente \| conferido |

- `removido`: rota, tópico, integração ou arquivo que deixou de existir. A
  linha fica aqui (com o substituto, se houver) para ninguém recriar o item
  nem reintroduzir a aresta sem nova evidência.
- `pendente` até um humano ou o dono confirmar; o lint do corpus conta as
  pendentes.
