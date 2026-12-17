# akp-init — fase 4 no OpenBot

Monta (ou atualiza) o time de agentes do AKP no OpenBot a partir de
`{engine_root}/roles/team.yml` + o profile do contexto. Idempotente: rodar de
novo atualiza. Só com o sim do usuário.

Todas as chamadas são ferramentas do OpenBot (`openbot.*`, via `openbot.tool_call`
quando não forem diretas). Carregar os esquemas de uma vez com
`openbot.tool_describe({names:[...]})` antes de começar.

## Checklist

```
- [ ] a. Ler roles/team.yml, os ROLE.md ativos (profile team.roles; vazio = todos
         cujo requires_tools_any bate com profile.tools) e ~/.akp/team-state.json
- [ ] b. Estado atual: openbot.list_agents + openbot.list_sections; casar agente↔papel
         pelo team-state (id) ou pelo título/descrição. Nunca duplicar.
- [ ] c. Plano: por papel → criar | atualizar (diff do AGENTS.md) | nada.
         Mostrar ao usuário e pedir ok uma vez (o plano lista os acessos que serão pedidos).
- [ ] d. Seção: reusar team.section ou criar (openbot.create_section);
         openbot.assign_agent_section para cada agente
- [ ] e. Agentes novos: openbot.create_agent (name = team.agent_names[papel] do profile,
         senão o name do ROLE.md; title e description do ROLE.md;
         sem team.agent_names, perguntar os nomes no plano (passo c) e gravar no profile;
         initialMessage curto: "leia seu AGENTS.md e responda pronto");
         modelo pelo model_tier → models.tiers.<nível> (profile sobre roles/team.yml models);
         conferir com a ferramenta ai-models (`models_query.py check`; provider harness:
         openbot.list_models) e openbot.list_models: modelo ausente → primeira reserva disponível,
         registrada no profile (models.on_rejected); model vazio → escolher pela descrição
         do nível; aplicar com openbot.update_profile
- [ ] f. AGENTS.md de cada agente = gerado (formato abaixo), escrito no workspace dele
         (`~/OpenBot/Agents/<id>/AGENTS.md`), lendo antes; o bloco "Ajustes locais" é preservado
- [ ] g. Skills por agente = catálogo ({engine_root}/skills/catalog.yml, roles do papel,
         sem status planned, requires_tools_any atendido por profile.tools)
         + profile.skills.extra[<papel>|'*'] − profile.skills.disabled
         + skills do contexto ({context_root}/.akp/skills/) ligadas em extra.
         openbot.list_local_skills; ausente → openbot.create_skill a partir da pasta
         (core: {engine_root}/skills/<id>; external: baixar repo@ref do catálogo com ok;
         contexto: a pasta dele); depois openbot.install_local_skill por agente.
         Com o hub da fase 3: link_skills.py --openbot-agent <papel>=<pasta do agente>
         liga ~/OpenBot/Agents/<id>/.claude/skills/<skill> ao hub. Validar num agente
         primeiro (o OpenBot pode recriar a pasta como cópia ao instalar).
         Skill instalada que não está na lista: listar no relatório, não remover.
- [ ] h. Pastas: openbot.add_agent_folders com team.yml folders (o dono aprova no cartão)
- [ ] i. Tabelas: openbot.list_tables; criar board e improvements se faltarem (skill openbot-data),
         com as colunas de team.yml tables. Tabela que já existe: comparar com SELECT * LIMIT 1
         e acrescentar só a coluna que falta (ALTER TABLE ADD COLUMN, sem CHECK); nunca
         renomear nem apagar coluna ou linha.
- [ ] j. Rotinas (team.yml routines; cada uma tem owner, template, limitPolicy):
         1. renderizar: python3 {engine_root}/scripts/render_routine.py --engine {engine_root}
            --context {context_root} --routine <id> --json --agents <papel>=<id>:<nome> ...
            (FALTA no contexto → completar profile/workflow.yml com o dono, nunca inventar)
         2. no agente owner: openbot.list_routines com o texto completo; achar a rotina pelo nome
         3. já existe → mostrar a diferença (instrução, agenda, limitPolicy) e só com ok
            openbot.update_routine; o texto atual do contexto é a referência: diferença que
            perde comportamento volta para o modelo ou para o workflow.yml, não para a rotina
         4. não existe → openbot.create_routine com ok, no fuso do usuário
         5. rotina no OpenBot que não está no team.yml → listar no relatório, não apagar
- [ ] k. Ferramentas: para cada id em profile.tools, ler tools/<id>/tool.yml:
         - secrets: openbot.list_api_keys; faltou → openbot.request_api_key (nunca no chat)
         - mcp: openbot.test_mcp_server; faltou → mostrar o cartão de sign-in que ele devolve
         - check: rodar o teste só leitura; falhou → relatar, não bloquear os outros
- [ ] l. Ping: openbot.send_message a cada agente novo/alterado ("responda pronto + o
         que falta para trabalhar"), expectsReply true; juntar as respostas
- [ ] m. Gravar ~/.akp/team-state.json: versão do engine (package.json), ids por papel,
         hash do AGENTS.md gerado, data
```

## AGENTS.md gerado

```markdown
<!-- gerado pelo akp-init <versão> em <data>; editar só o bloco "Ajustes locais" -->
# <name> (AKP)

<corpo do ROLE.md, sem o frontmatter>

## Do contexto <context>
- Contexto: {context_root}; profile: {context_root}/.akp/profile.yml
- Ferramentas ativas: <profile.tools> → {engine_root}/tools/<id>/TOOL.md
- Ambientes: <resumo de profile.environments>
- Só com ok humano: <profile.policies.human_approval>
- Nunca: <profile.policies.forbidden>
- Quem é quem: <papel → nome do agente no OpenBot>

## Regras comuns
<flows de team.yml common_flows, resumidos com link>

## Ajustes locais
<!-- preservado entre execuções; regras deste local que ainda não viraram profile/standards -->
```

## O que só o usuário faz

O OpenBot não deixa a skill: dar acesso total, ligar Computer Use, aprovar pastas,
digitar chaves ou fazer sign-in. A skill pede pelos cartões do OpenBot e espera.

## Atualização

`team-state.json` com versão anterior → mostrar o diff por agente (AGENTS.md, skills,
rotinas) e aplicar com ok. Nunca sobrescrever "Ajustes locais" nem o contexto.
Antes de trocar um AGENTS.md escrito à mão pelo gerado: `scripts/team_parity.py check`
precisa passar.

## Relatório

| Papel | Agente | Ação | Faltando |
|---|---|---|---|
| release | Release | atualizado | chave GITLAB_TOKEN |
