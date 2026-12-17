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
- Valores das ferramentas: <tools_config não secreto das ferramentas ativas>
- Padrões do seu papel: <standards/team/<papel>-*.md + destinos standards: do ledger>
- Skills: <frontmatter skills + skills.extra> → <hub>/<id>/SKILL.md
- Modelo: <model_tier> → <team.model_map>; sub-agente de leitura → <model_map.subagent_read>
- Quadro: <team.board: key, columns, stage_values>
- Ambientes: <resumo de profile.environments>
- Liberado sem pedir ok: <policies.autonomous do papel e de "todos">
- Só com ok humano: <profile.policies.human_approval>
- Nunca: <profile.policies.forbidden>
- Quem é quem: <papel → nome do agente no OpenBot>

## Regras comuns
<flows de team.yml common_flows, resumidos com link>
<nota do harness: send_message com expectsReply true para pedido, false para aviso>

## Ajustes locais
<!-- preservado entre execuções; regras deste local que ainda não viraram profile/standards -->
```

Placeholders do ROLE (`{engine_root}`, `{context_root}`, `{activities}`, `{paths.*}`,
`{skills.dir}`) saem resolvidos. `render_agent_md.py --check` falha se sobrar placeholder,
se um standard do ledger não existir ou se uma skill não estiver no hub: corrigir o
contexto (ou o ROLE) antes de aplicar, nunca o arquivo gerado.

## O que só o usuário faz

O OpenBot não deixa a skill: dar acesso total, ligar Computer Use, aprovar pastas,
digitar chaves ou fazer sign-in. A skill pede pelos cartões do OpenBot e espera.

## Atualização (modo update)

Quando já existe time (`team-state.json`, ou agentes com AGENTS.md), o akp-init roda
neste modo. Um plano, um ok, e cada passo grava backup.

1. **Engine**: `git pull --ff-only` no `engine_root`; relatar commits novos. Mudança
   local no engine → parar e mostrar (não descartar).
2. **Skills**: `scripts/link_skills.py --engine E --context C` (dry-run, depois
   `--apply --replace-copies`). `FALTA FONTE` = skill pedida sem fonte: pôr no catálogo
   ou em `skills.context_dir`.
3. **Config**: `akp-config check`. Chave desconhecida que é genérica → propor no
   `profile.schema.json` (branch do engine); específica → `Ajustes locais`.
4. **Paridade**: `team_parity.py init` (regras novas dos AGENTS.md atuais entram no
   ledger) e classificar só as novas; `team_parity.py check` precisa dar PARIDADE OK.
5. **Render + lint**: `render_agent_md.py --check` e `render_routine.py` para cada papel,
   numa pasta de staging. Erro do `--check` → corrigir o contexto antes de seguir.
6. **Revisão de qualidade**: para cada papel, comparar o AGENTS.md atual com o gerado
   regra a regra (um sub-agente de leitura por 3-4 papéis). Classes: OK, ENFRAQUECIDA
   (regra está só num arquivo que o gerado não aponta, ou perdeu detalhe), CONTRADIÇÃO
   (ROLE, flow ou profile dizem outra coisa), PERDIDA. Toda ENFRAQUECIDA vira ponteiro
   ou chave do profile; toda CONTRADIÇÃO vira pergunta ao usuário. Só segue com zero
   PERDIDA e zero ENFRAQUECIDA.
7. **Diff e aplicação**: diff por agente (AGENTS.md, skills, rotinas, modelo pelo
   `team.model_map`). Com ok: backup em `~/.akp/backup/<data>/`, trocar, gravar
   `team-state.json` (versão, hash por agente) e pingar cada agente.
8. **Rollback**: `~/.akp/backup/<data>/` restaura AGENTS.md e rotinas; o relatório
   final mostra o caminho.

Nunca sobrescrever "Ajustes locais" nem o contexto.

## Relatório

| Papel | Agente | Ação | Faltando |
|---|---|---|---|
| release | Release | atualizado | chave GITLAB_TOKEN |
