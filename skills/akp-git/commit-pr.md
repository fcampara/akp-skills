# Commit e PR (akp-git)

Guard: `{engine_root}/skills/akp-git/scripts/git_guard.py`.

## Commit — só sob pedido, após o usuário fazer as reviews, fora da base

Ordem fixa:

1. `git status` / `git diff` (staged + unstaged) / `git log -5 --oneline`
2. `git_guard.py assert-not-base` — `on-base` → criar branch da atividade; **não** commit
3. Não staged secrets (`.env`, credentials, etc.)
4. **Reviews do usuário (obrigatório)** — não disparar review automático; pedir se pendente
5. Mensagem PT-BR via HEREDOC — subject (porquê) + **corpo (resumo do que foi feito)**
6. `git log -1 --format='%B' | git_guard.py assert-message`
7. Comentário de entrega — só se `git.delivery_comment.enabled`

### Forma da mensagem

```bash
git commit -m "$(cat <<'EOF'
fix(DEP-3434): restaurar path GCS ATC sem prefixo BCB_REPORTS

Resumo: o job ATC lia o bucket com prefixo BCB_REPORTS e quebrava o
relatório em INT. Removi o prefixo no path HML e alinhei o conf ao
layout ATC. Sem mudança de schema.

EOF
)"
```

| Parte | Função |
|---|---|
| Subject | Porquê, 1 linha |
| Corpo após linha em branco | O que foi feito na atividade (causa → correção → efeito). Não listar arquivos. |

**Proibido:** `--trailer`; `Co-authored-by` de Cursor/Copilot/Claude/IA; subject sem corpo;
commit/`amend` na branch-base.

### Trailer de IA no HEAD

O harness pode injetar trailer **depois** do commit. Se `assert-message` sair
`ai-trailer` e o commit for desta rodada **sem** push:

```bash
git log -1 --format='%B' \
  | python3 {engine_root}/skills/akp-git/scripts/git_guard.py sanitize-message \
  > /tmp/akp-commit-msg
python3 {engine_root}/skills/akp-git/scripts/git_guard.py assert-message --file /tmp/akp-commit-msg
git commit --amend -F /tmp/akp-commit-msg
git log -1 --format='%B' | python3 {engine_root}/skills/akp-git/scripts/git_guard.py assert-message
```

Não push enquanto o segundo assert falhar. Co-author **humano** permanece.

## Template de PR

Voz e formato: regra única em [SKILL.md § Descrições geradas](SKILL.md#descrições-geradas-obrigatório)
(modelo copiável, voz de produto, caso de PR sem jornada de usuário).

Preencher o template do repo **sem** transformar Descrição/Contexto em
changelog de implementação (sem path, DTO, token, comando, SHA).

```bash
python3 {engine_root}/skills/akp-git/scripts/git_guard.py find-pr-template --repo .
```

Procura, nesta ordem: `git.pr_body_template` do profile (se o arquivo existir);
`.github/pull_request_template.md`; `.github/PULL_REQUEST_TEMPLATE.md`;
`docs/pull_request_template.md`; raiz `pull_request_template.md`;
`.azuredevops/pull_request_template.md`; globs
`.github/PULL_REQUEST_TEMPLATE/*`, `.gitlab/merge_request_templates/*`.

`template=<path>` → preencher **esse** arquivo (manter headings).
Slot de resumo: heading `Summary` / `Descrição` / equivalente. Conteúdo
**obrigatório**: especificação de produto (jornada / o que o usuário ganhou;
sem jornada → efeito operacional, ver SKILL.md).
Não listar arquivos. Não criar `## Summary` paralelo se o template já tem o slot.

`template=none` → playbook do contexto; senão o fallback:

    ## Descrição
    <o que o usuário passa a ver ou fazer, e o que ficou de fora>

    ## Como testar
    - [ ] <passo de tela, ou comportamento observável se não houver tela>

Título: `git.pr_title_template`. Sem menção a IA.

## Visão geral da mudança (fluxo, integração ou schema)

**Quando:** obrigatória só se o PR muda **fluxo, integração ou schema**: conexão de
tópicos/filas Pub/Sub, chamada a API externa, migration ou mudança de banco,
contrato entre serviços. Ajuste pequeno (texto, estilo, correção local, refactor
sem efeito em fluxo) **não** leva diagrama.

**Voz:** a descrição do PR continua em voz de produto (regra de
[SKILL.md § Descrições geradas](SKILL.md#descrições-geradas-obrigatório)). O técnico
(nome de tópico, serviço, tabela) mora **só no diagrama**; fora dele, sem path,
classe ou SHA.

**Diagrama:** bloco ` ```mermaid ` (o GitHub renderiza). `flowchart` para fluxo e
serviços; `sequenceDiagram` para chamadas. Marcar nó **novo**, **alterado** e
**removido** com `classDef` e incluir a legenda no próprio diagrama. Abaixo dele,
2 a 4 linhas: o que mudou e o que ficou de fora.

Modelo (copiar e adaptar; manter os 3 `classDef` e a legenda):

````markdown
## Visão geral da mudança

```mermaid
flowchart LR
  A[Serviço origem] -->|publica| T1([tópico-novo])
  T1 -->|assina| B[Serviço destino]
  A -. removido .-> T0([tópico-antigo])
  B --> DB[(tabela alterada)]

  classDef novo fill:#d4f8d4,stroke:#1a7f1a,color:#000
  classDef alterado fill:#fff3bf,stroke:#b58900,color:#000
  classDef removido fill:#ffd6d6,stroke:#c92a2a,color:#000,stroke-dasharray:4 3
  class T1 novo
  class DB alterado
  class T0 removido

  subgraph Legenda
    direction LR
    L1[novo]:::novo
    L2[alterado]:::alterado
    L3[removido]:::removido
  end
```

**Mudou:** <1 a 2 frases, em linguagem de produto>.
**Ficou de fora:** <o que não muda neste PR>.
````

**Aviso do guard (não bloqueia):**

```bash
python3 {engine_root}/skills/akp-git/scripts/git_guard.py check-diagram \
  --base "origin/<base>" --body-file <corpo-do-pr.md>
```

Saída `diagram=` : `not-required` | `ok` | `missing` (com `warning=`) |
`unknown-body` (sem descrição informada). Exit sempre 0, exceto `bad-base`/`not-git`.
Heurística (simples, só pistas): lista `reasons=` do que disparou.

| Pista | Exemplos |
|---|---|
| Caminho de schema | `migrations/`, `*.sql`, `db/changelog`, `*.proto`, `*.avsc`, `openapi*.yaml`, `schema*.json` |
| Caminho de integração | nome com `pubsub`, `topic`, `subscription`, `queue`, `kafka`, `rabbit`, `sqs`, `webhook`, `publisher`, `consumer`, `listener`, pasta `integrations/` ou `clients/` |
| Linha adicionada no diff | `google_pubsub_topic`, `PublisherClient`, `@KafkaListener`, `FeignClient`, `WebClient`, `RestTemplate` |

Ignorados como pista: docs (, ), testes, mocks e .
Falso positivo: ignorar o aviso e dizer no PR por que não há mudança de fluxo.
Falso negativo: vale a regra de "quando" acima; o guard só ajuda.

**Precedência:** padrão do projeto (template do repo, `CLAUDE.md`, playbook do
contexto) vale; sem padrão, usar este modelo. Autoria continua humana: sem
trailer de IA (`assert-message` já barra).

Entregar no chat: cerca do título, cerca do corpo. Nada de prosa solta.

## Comentário de entrega (se o gancho estiver ligado)

**Tom:** simples, direto, técnico. Causa → correção → efeito.

| Artefato | Conteúdo |
|---|---|
| Commit | Subject = porquê; corpo = resumo da atividade |
| Tracker (1 comentário) | **Resolução** + **PR** — sem chave duplicada, Commit, Próximo, target |

```markdown
### <repo>

**Resolução:** <causa>. <correção (onde)>. <efeito>.

**PR:** <url>
```

**Anti-spam:** 1º post guarda `comment.id` no `ROADMAP.md`; updates usam id.
Nunca recriar o mesmo tema.
