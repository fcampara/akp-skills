# AKP como produto: time de agentes, ferramentas e boot no OpenBot

Status: rascunho (2026-12-16). Decisão de produto do dono do AKP.

## Princípios

1. O AKP (este repo) é o produto versionado. Contextos não entram aqui: são gerados em cada local (`akp-init` + `akp-analyse` + `akp-config set`).
2. Os agentes são especialistas no AKP, não num cliente. Papel genérico aqui; o que é do local vem do contexto (`profile.yml`, `standards/`, `policies`).
3. Ferramentas (GitLab, Jenkins, Jira, Veracode, Sonar, Consul, Datadog...) são pacotes em `tools/`. O `profile.yml` diz quais o local usa; o pacote diz como usar, testar o acesso e quais são as travas.
4. Uma porta de entrada: o `akp-init`. Ele valida se a máquina pode usar o AKP, cria as pastas, faz as configurações e, se detectar o OpenBot, pergunta se deve configurar o time. Por enquanto o OpenBot é o único harness com configuração de time.

## akp-init: 4 fases

| Fase | O que faz | Bloqueia? |
|---|---|---|
| 1. Validar a máquina | preflight: SO, git, python3 (+PyYAML, jsonschema), node/fnm, npx, acesso de escrita no HOME, acesso ao repo do engine | sim, se faltar item obrigatório; imprime a correção |
| 2. Criar pastas | `~/.akp/`, `engine_root` (clone, com o path confirmado pelo usuário) e o contexto: procura um existente (ver abaixo); só cria `context_root` + esqueleto `.akp/` se o usuário escolher "novo" | não sobrescreve nada existente |
| 3. Configurar | registry `~/.akp/config.yml`, registro das skills por link, `akp-config check` | não; exibe avisos |
| 4. Harness | detecta o OpenBot → pergunta "quer que eu configure os agentes no OpenBot?" → sim: `references/harness-openbot.md` | só segue com o sim do usuário |

### Contexto existente (fase 2)

Antes de criar qualquer contexto, procurar, sem varrer o disco inteiro:

1. `contexts[]` do `~/.akp/config.yml`.
2. `.akp/profile.yml` no diretório atual e nos pais (projeto aberto já com contexto).
3. Pastas de contexto conhecidas: `~/projects/context/*`, e paths informados pelo usuário antes.

Achou → uma pergunta só, com o que encontrou (nome, path, `profile` preenchido ou esqueleto, data do último `akp-analyse`):

- **Usar o existente** (padrão se houver só um): registra no registry se faltar, não toca em nada, roda `akp-config check` e segue. Na fase 4, o questionário só pergunta o que faltar no profile.
- **Criar novo**: pede nome e `context_root` (nunca dentro de um contexto existente).
- **Não registrar agora**.

Contexto existente com `schema_version` antigo → oferecer a migração do esquema (com diff e ok), nunca migrar sozinho. Agentes OpenBot já criados para esse contexto (`~/.akp/team-state.json`) → a fase 4 entra em modo atualização.

### Detecção do OpenBot (fase 4)

Em ordem; o primeiro sinal decide:

1. Ferramentas `openbot.*` disponíveis na sessão (ex.: `openbot.create_agent`, `openbot.tool_search`). Sinal forte e o único suficiente para configurar, porque a configuração usa essas ferramentas.
2. Variável de ambiente `OPENBOT_AGENT_PROCESS=1` (vale para qualquer provider). Complemento só no Claude: `CLAUDE_CODE_ENTRYPOINT=openbot`.
3. Diretório de trabalho dentro de `~/OpenBot/Agents/<id>/`.

Com 2 ou 3, mas sem o 1: "estou no OpenBot, mas sem as ferramentas de configuração" → relatar e parar (sem fallback por arquivo ou shell). Nenhum sinal: informar que, por enquanto, a configuração de time só existe para o OpenBot e terminar o init normalmente.

## Layout novo

```
skills/akp-init/
  SKILL.md                      4 fases: validar, pastas, configurar, harness
  references/harness-openbot.md  como criar e configurar o time no OpenBot
roles/<papel>/ROLE.md           orquestrador, refinamento, tech-lead, dev-backend,
                                dev-frontend, reviewer, revisor-mudancas,
                                revisor-seguranca, release, qa, bug-hunter, devops
roles/team.yml                  manifesto: papéis, nível de modelo, skills, tools,
                                pastas, rotinas, tabelas, quem fala com quem
flows/                          feature (com e sem TI), bug, FAIL do QA,
                                paralelismo, economia de tokens, melhoria contínua
tools/<ferramenta>/
  TOOL.md                       como usar, travas, o que só humano faz
  tool.yml                      credenciais (nome da chave), teste de acesso,
                                papéis que usam
  scripts/                      ex.: gitlab_ci.py, veracode_api.py
```

## Esquema do profile (contexto) — campos novos

```yaml
tools: [gitlab, jenkins, jira, veracode, sonar, consul, datadog]
environments:            # nomes e quais repos têm cada um
gitflow:                 # padrão + exceções por repo (ou standards/gitflow/<repo>.md)
tracker.workflow:        # status e quem move
policies:                # o que só humano aprova (PROD, GMUD, merge na main,
                         # comentário no tracker, ambientes proibidos)
team:
  harness: openbot
  section: <nome>
  roles: [..]            # subconjunto de roles/team.yml
```

## Fase 4 no OpenBot (`references/harness-openbot.md`)

Gatilho: OpenBot detectado e o usuário respondeu sim (ou já pediu "configure os agents no OpenBot", o que vale como sim).

Pré-requisito: profile preenchido (`akp-config check` sem erro em `tools`, `environments`, `policies`). Faltou → o init pergunta num questionário só, ou para e manda para o `akp-config set`. Nunca chuta.

Checklist (idempotente; rodar de novo = atualizar):

```
- [ ] a. Ler roles/team.yml e o profile; calcular o plano (criar / atualizar / nada)
- [ ] b. Mostrar o plano ao usuário e pedir ok (cria agentes e pede acessos)
- [ ] c. Seção: reusar ou criar (openbot.create_section)
- [ ] d. Por papel: achar agente existente pelo papel (list_agents) ou criar
         (openbot.create_agent); modelo pelo nível do manifesto
- [ ] e. AGENTS.md gerado = ROLE.md + recorte do profile/policies do local
         + bloco "ajustes locais" preservado entre execuções
- [ ] f. Skills: install_local_skill das skills do papel (link para o clone)
- [ ] g. Pastas: add_agent_folders (repos_root, context_root, Shared) — o dono aprova
- [ ] h. Tabelas: quadro de cards e melhorias (openbot-data), se não existirem
- [ ] i. Rotinas: resumo diário e varredura do tracker (create_routine), do orquestrador
- [ ] j. Ferramentas: para cada tool do profile, rodar o teste de acesso do tool.yml;
         sem chave → openbot.request_api_key; MCP → test_mcp_server
- [ ] k. Verificação: cada agente responde um "ping" de leitura; relatório final
- [ ] l. Gravar ~/.akp/team-state.json (versão do AKP instalada, ids dos agentes)
```

O que só o usuário faz (o init pede e espera): acesso total, Computer Use, aprovação de pastas, chaves e sign-ins.

## Atualização (versão)

Rodar a fase 4 de novo compara `team-state.json` com a versão do repo, mostra o diff por agente e aplica com ok. O bloco "ajustes locais" e o contexto nunca são sobrescritos.

## Caminho de volta (melhoria contínua)

Agente melhora uma skill, tool ou papel localmente → registra na tabela de melhorias → o orquestrador junta, gera o diff numa branch deste repo e abre o PR; merge só com ok do dono.

## Migração do time piloto atual

1. Reconciliar as skills instaladas (cópias divergentes) com este repo; trocar cópias por links.
2. Ampliar o esquema do profile; preencher o do contexto piloto a partir dos AGENTS.md atuais.
3. Extrair `tools/` dos AGENTS.md, skills específicas do contexto e scripts compartilhados.
4. Extrair `roles/` (genérico) dos AGENTS.md; o específico vai para o profile/standards do contexto.
5. Escrever `references/harness-openbot.md` + fase 4; testar o boot num OpenBot limpo
   (aceite: "configure os agents no OpenBot" monta o time e um card roda ponta a ponta).

## Fora do escopo

- Versionar contextos neste repo.
- Marketplace.

## Skills pré-definidas e skills de processo (2026-12-16)

- `skills/catalog.yml` é a fonte única de "qual skill vai para qual papel": core (deste repo),
  external (terceiro, pinado por commit) e process.
- O akp-init instala o catálogo: fase 3 no harness do humano, fase 4 em cada agente do OpenBot.
- **Skill de processo** = um procedimento que humano e agente rodam do mesmo jeito
  (ex.: mudar status no tracker, escrever relatório de bug). Regras:
  - frontmatter `executed_by: [human, agent]`;
  - passos sem ferramenta exclusiva de um harness, ou com alternativa manual;
  - valores do local vêm do profile (`tracker.workflow`, `tools_config`), nunca no texto.
- Processo só de um local (ex.: publicar uma lib interna) fica no contexto,
  `{context_root}/.akp/skills/`, ligado por `profile.skills.extra` e `profile.skills.human`.
- `scripts/tests/test_catalog.py` garante que ROLE.md e catálogo não divergem.
