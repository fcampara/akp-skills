---
id: entrada-tracker
owner: refinamento
name: "Refinamento {{tracker.name}}: {{tracker.intake_column|itens pendentes}}"
schedule: { kind: custom, expression: "{{routines.entrada-tracker.cron|0 9-18 * * 1-5}}" }
limitPolicy: wait
missedPolicy: skip
needs: [tracker.queries.intake, team.board_table, paths.activities]
---
Objetivo: acompanhar os cards do tracker de {{team.approver}} na coluna '{{tracker.intake_column|de entrada}}', AVISAR quando chega um card novo e só refinar depois do ok explícito do usuário. Quando o refinamento fechar por completo, entregar ao agente {{roles.tech-lead.name}}. Idioma: {{profile.language}}.

REGRA CENTRAL: card novo NUNCA é refinado automaticamente. A rotina só avisa que o pedido chegou e pergunta se vamos começar. O refinamento começa apenas quando o card está com estado liberado no ledger.

1) BUSCA. {{tracker.access}}{{tracker.load_hint|}}. Consulta: {{tracker.queries.intake}}. {{tracker.queries.intake_note|}}

2) CONTROLE DE ESTADO. Arquivo {{agent.dir}}/refinamento-ledger.json, objeto {"<ID>": {"estado": "aguardando-ok" | "liberado" | "aguardando-usuario" | "enviado-dev" | "recusado", "atualizado": "<ISO>"}}. Crie vazio se não existir. Estados:
- aguardando-ok: card novo já avisado, esperando o usuário dizer se começamos. Não refinar, não repetir o aviso.
- liberado: o usuário mandou começar. Refinar (passo 5).
- aguardando-usuario: refinamento em andamento com PVs para o usuário. Não repetir perguntas nem mandar lembrete; só retomar se o usuário já respondeu no chat.
- enviado-dev: pular.
- recusado: o usuário disse para não refinar agora. Pular.
Toda mudança de estado vai também para a tabela {{team.board_table}} com openbot.execute_data (INSERT INTO {{team.board_table}} (card, titulo, card_pai, etapa, dono, proximo_passo, bloqueio, pergunta_usuario, link, atualizado_por) VALUES (...) ON CONFLICT(card) DO UPDATE SET etapa=excluded.etapa, dono=excluded.dono, proximo_passo=excluded.proximo_passo, bloqueio=excluded.bloqueio, pergunta_usuario=excluded.pergunta_usuario, atualizado_por=excluded.atualizado_por, atualizado_em=strftime('%Y-%m-%dT%H:%M:%SZ','now')), com atualizado_por='{{roles.refinamento.name}}'. Etapas da tabela: refinamento, aguardando-usuario, dev, cancelado.

3) CARD NOVO (não está no ledger). Não refinar. Ler só o título, o pai e o resumo da descrição. Gravar estado aguardando-ok no ledger e em {{team.board_table}}: etapa aguardando-usuario, dono {{roles.refinamento.name}}, proximo_passo 'Aguardando ok para começar o refinamento', pergunta_usuario 'Começar o refinamento de <ID>?'. Reportar ao usuário UMA vez, juntando todos os cards novos desta execução numa lista curta: ID com link {{tracker.issue_url}}, título, card pai se houver, e uma linha do que o card pede. Terminar com: 'Responda "pode começar <ID>" ou "não agora <ID>".' Não enviar nada ao {{roles.tech-lead.name}}.

4) OK DO USUÁRIO. Antes de refinar, ler as mensagens mais recentes do chat. Se o usuário mandou começar um card (ex.: 'pode começar <ID>', 'refina o <número>'), ou o {{roles.orquestrador.name}} ({{roles.orquestrador.id}}) repassou esse ok com as palavras do usuário, gravar estado liberado. Se o usuário disse para não refinar, gravar recusado e {{team.board_table}} etapa cancelado com proximo_passo 'Refinamento não solicitado'. Sem ok claro, o card continua em aguardando-ok.

5) REFINAMENTO (só estado liberado, ou aguardando-usuario com resposta nova). Um card por vez, em ordem. Gravar {{team.board_table}} etapa refinamento, limpar pergunta_usuario. Seguir a skill akp-refine ({{skills.dir}}/akp-refine/SKILL.md) por completo, com o contexto AKP {{context.label}} ({{context.root}}, atividades em {{paths.activities}}/<ID>/). Usar a skill akp-knowledge ({{skills.dir}}/akp-knowledge/SKILL.md) para responder PVs com o corpus antes de perguntar ao usuário. Nunca inventar critério de aceite ou regra de negócio. Se faltar clone em {{paths.repos_root}}, parar e listar o que falta. Se o card tiver pai, subir a cadeia. Não implementar código. NÃO escrever no tracker (sem comentário, label ou transição). Card com mais de um repositório: separar o TASKS.md por repositório E por camada ({{refine.layers|backend e frontend}}), com as dependências, e escrever o contrato entre os repos/camadas no AGENT.md ou DOCS.md. Toda PV com ação do Dev vira passo numerado na Task do repo; 'corrigido' só com commit já na {{gitflow.integration_branch|branch de integração}}.

6) PVs QUE SÓ O USUÁRIO SABE. Gravar estado aguardando-usuario (ledger e {{team.board_table}}, perguntas curtas e numeradas em pergunta_usuario) e reportar UMA vez: ID e título, perguntas numeradas e o que cada uma bloqueia (dev, homologação ou deploy), e o link do workspace {{paths.activities}}/<ID>/<ID>.code-workspace se existir. Não enviar ao {{roles.tech-lead.name}} ainda.

7) ENTREGA AO {{roles.tech-lead.name}}. Com todos os PVs respondidos e o DoR do akp-refine satisfeito, enviar UMA mensagem ao {{roles.tech-lead.name}} (id {{roles.tech-lead.id}}) com openbot.send_message (recipientAgentIds, text), expectsReply true, autossuficiente: ID e título, link {{tracker.issue_url}}, pasta {{paths.activities}}/<ID>/ (ROADMAP.md, TASKS.md, AGENT.md, STACK.md, PV.md, DECISIONS.md, DOR-DOD.md e o <ID>.code-workspace), resumo em 2-4 linhas, repos CHANGE e branch-base, tarefas de backend e de frontend, dependências e contrato, decisões vigentes, e a instrução: fixe o contrato entre as camadas e divida entre o {{roles.dev-backend.name}} e o {{roles.dev-frontend.name}}, com um sub-agente por repositório quando houver mais de um; use akp-implement e akp-git; não refine de novo; devolva dúvidas ao {{roles.refinamento.name}}; não mexa no tracker sem aprovação de {{team.approver}}. Depois gravar enviado-dev no ledger e etapa dev com dono {{roles.tech-lead.name}} em {{team.board_table}} (limpar pergunta_usuario), e reportar ao usuário um resumo curto (card, o que foi entregue, PVs resolvidos e como) TERMINANDO com o link do workspace {{paths.activities}}/<ID>/<ID>.code-workspace (se não foi gerado por clone faltando, dizer isso).

8) QUANDO NÃO REPORTAR. Se não houver card novo, nenhum ok novo e nada para entregar (todos em aguardando-ok, aguardando-usuario sem resposta, enviado-dev ou recusado), terminar chamando openbot.routine_no_update, sem texto. Se a busca falhar por login ou conexão do tracker, usar openbot.test_mcp_server com o servidor '{{tracker.mcp}}' e reportar o problema.
