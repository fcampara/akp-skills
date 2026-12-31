# Painel do fluxo (quem atualiza o quê)

Objetivo: o usuário vê, num painel só, em que etapa cada card está, com qual agente, quais PRs estão abertos e o que está em watch. O painel lê tabelas do banco compartilhado do OpenBot. Poucos campos, uma escrita curta por mudança de etapa, sem narrar no chat.

## Tabelas

| Tabela | Conteúdo | Quem escreve |
|---|---|---|
| `akp_cards` | um card ou subtarefa por linha: etapa, dono, próximo passo, bloqueio, pergunta ao usuário, link | os agentes (regra abaixo) |
| `akp_prs` | PR aberto: head, CI, veredito do revisor de IA, mergeable, quem espera | o job Python (`tools/painel/scripts/atualizar_painel.py`); só o campo `aguardando` é manual (o `release` ou o dono do card preenche, o job preserva) e `card` é preservado se já preenchido |
| `akp_watch` | rotinas e pipelines em watch (PR, Atlantis, deploy) | o job Python para o que vem do GitHub; `devops` e `release` para Atlantis, deploy e VPN/GCP |

## Regra comum

- Mudou de etapa, passou o bastante a outro papel, bloqueou ou desbloqueou: UMA escrita na própria linha de `akp_cards` (`INSERT OR REPLACE` com a chave do card; subtarefa = `CARD/Tn`), no mesmo turno da mudança. Nada de resumo extra no chat por causa disso.
- Campos: `etapa` (curta, com o estado: ex. "em andamento", "aguarda parecer", "pronta"), `dono` (papel, não pessoa), `proximo_passo`, `bloqueio` (quem decide), `pergunta_usuario` (só o que é do humano), `link` (URL https clicável: PR, branch no GitHub, run do pipeline, Jira; nunca caminho de arquivo local), `atualizado_em` (ISO com fuso).
- Nunca gravar segredo, token, dado pessoal, nome de pessoa nem corpo de mensagem. Fato não confirmado vai como "não verificado".
- Não escrever em `akp_prs` (é do job). Se o painel de PR estiver errado, avisar o `orquestrador`.
- Sem escrita no painel quando nada mudou.

## Por papel

- `refinamento`: cria a linha do card e das subtarefas ao refinar; etapa "refinado, pronto para o tech lead"; dono; pergunta ao usuário aberta.
- `tech-lead`: divide em subtarefas (uma linha por tarefa com `dono`), atualiza etapa do card pai a cada transição e fecha com "entregue" quando as subtarefas fecham.
- `dev-backend`, `dev-frontend`: a própria subtarefa: "em andamento", "pronta, aguarda parecer", bloqueio.
- `reviewer`, `revisor-seguranca`, `revisor-mudancas`: etapa da subtarefa ou do card ao dar o parecer ("aprovado", "com ressalvas", "reprovado") e o ponto que bloqueia.
- `qa`: etapa de teste ("teste em andamento", "PASS", "FAIL", "PARTIAL") e o que não rodou.
- `release`: PR aberto, merge, deploy por ambiente, apply de IaC com plan; ok humano pendente em `pergunta_usuario`.
- `devops`: dono do job do painel; `akp_watch` de Atlantis, GCP, VPN e deploy; confere o job quando o painel divergir da API.
- `bug-hunter`: card de bug com causa e etapa da investigação.
- `orquestrador`: coerência do quadro com o tracker e com o estado real, perguntas pendentes ao usuário, varredura de card parado.

## Job Python

- `atualizar_painel.py` roda sem modelo, a cada 15 minutos em horário comercial, lê a API do GitHub somente leitura e grava `akp_prs` e as partes de `akp_watch` vindas do GitHub.
- `--texto` imprime o resumo do painel para um card do OpenBot com atualização automática.
- Token só por variável de ambiente, nunca impresso.
