# Fluxo: feature

```mermaid
flowchart LR
  refine[feature.refine] --> contract[feature.contract]
  contract -->|com gatilho| plan_review[feature.plan_review]
  plan_review -->|uma rodada; bloqueante vira passo| dev[feature.dev]
  contract -->|sem gatilho| dev
  dev --> review[feature.review]
  review -->|request changes| dev
  review --> integrate[feature.integrate]
  integrate --> release[feature.release]
  release --> qa[feature.qa]
  qa -->|PASS| release_finish[feature.release_finish]
  release_finish --> prod[feature.prod]
  qa -->|FAIL| qa-fail.report
```

## Passos

1. **Refinamento**: card pronto para dev (atividades, critérios de aceite, repos, `Gatilhos técnicos:`). Dúvidas ao humano num questionário só.
   ```yaml
   estado: feature.refine
   dono: refinamento
   skill: akp-refine
   momento_entra: refinement_started
   momento_sai: refinement_done
   entra: ok do humano, ou dossiê de bug com a seção Por aplicação
   sai: TASKS.md com critérios de aceite, a linha Gatilhos técnicos e o workspace; dúvidas ao humano num questionário só
   próximo: feature.contract
   ```
2. **Tech lead**: recebe a demanda técnica; contrato entre camadas antes de qualquer consumo, mais as notas técnicas ao QA; divide por repo entre os devs.
   ```yaml
   estado: feature.contract
   dono: tech-lead
   skill: akp-knowledge
   momento_entra: refinement_done | qa_failed
   momento_sai: não move | ready_for_dev
   entra: TASKS.md entregue, com critérios de aceite e a linha Gatilhos técnicos
   sai: contrato escrito em AGENT.md ou DOCS.md (com casos aceita/rejeita, paridade entre camadas e transições de estado quando houver) e notas técnicas ao QA; sem gatilho, mover para ready_for_dev; com gatilho, não mover a coluna
   próximo: feature.plan_review | feature.dev
   ```
3. **Revisão do plano** (depois do contrato e antes dos devs, só com gatilho marcado no refinamento em `Gatilhos técnicos:` do TASKS.md): revisor-mudancas sempre; revisor-seguranca com gatilho de segurança; achados viram passos no TASKS.md; uma rodada; o reviewer fica fora.
   ```yaml
   estado: feature.plan_review
   dono: tech-lead
   skill: akp-knowledge
   momento_entra: não move
   momento_sai: ready_for_dev
   entra: contrato escrito e gatilho técnico marcado em Gatilhos técnicos
   sai: uma rodada de revisão do plano; achado bloqueante vira passo na Task
   próximo: feature.dev
   ```
4. **Devs**: um sub-agente por repo quando há 2+ repos; testes e playbook de segurança ao escrever.
   ```yaml
   estado: feature.dev
   dono: tech-lead
   skill: akp-implement
   momento_entra: ready_for_dev | dev_started | review_rejected
   momento_sai: awaiting_review
   entra: contrato escrito (e plano revisado, se havia gatilho), ou review com request changes
   sai: Tasks feitas, com testes, e commits só na branch de trabalho (git_guard.py, sem push)
   próximo: feature.review
   ```
5. **Reviewer**: uma review por repo, eixos em paralelo (standards, spec, mudanças, segurança). Com gatilho de segurança na triagem do reviewer (entrada de usuário, auth, segredos, arquivos, requisições de saída, dependência nova): o reviewer aciona o revisor-seguranca, que revisa o diff pelo playbook e pelos arquivos de CWE. Sem gatilho, o eixo de segurança fica no próprio reviewer. Ajustes, se houver, voltam ao dev.
   ```yaml
   estado: feature.review
   dono: reviewer
   skill: akp-review
   momento_entra: awaiting_review | in_review
   momento_sai: review_rejected | não move
   entra: dev terminou; commits na branch de trabalho
   sai: um veredito por repo; Approve não move a coluna; request changes grava review_rejected e volta ao dev
   próximo: feature.integrate | feature.dev
   ```
6. **Tech lead (integração)**: confere o contrato ponta a ponta e passa ao release com a ordem de subida. O release cuida de todos os repos (PR, merge, deploy, cherry-pick, branch de release).
   ```yaml
   estado: feature.integrate
   dono: tech-lead
   skill: akp-knowledge
   momento_entra: não move
   momento_sai: não move
   entra: review aprovado em todos os repos
   sai: contrato conferido ponta a ponta e a ordem de subida entregue num pedido só ao release
   próximo: feature.release
   ```
7. **Release**, conforme `environments` de cada repo:
   ```yaml
   estado: feature.release
   dono: release
   skill: akp-git
   momento_entra: não move
   momento_sai: awaiting_qa
   entra: pedido do tech lead com a ordem de subida
   sai: ambiente no ar e confirmado, corpus atualizado depois do merge
   próximo: feature.qa
   ```
   - **com ambiente de integração**: PR para a secundária → merge → deploy de integração → confirma o ambiente → QA → promoção como diz o gitflow do repo (`standards/gitflow/<repo>.md`, seção "Promoção": automática ou com ok humano; sem definição, perguntar ao humano e gravar) → cherry-pick só do card para a branch do ambiente de homologação → scan rápido → deploy → QA. Na homologação, vários cards juntos valem (cherry-pick só dos commits de cada card).
   - **sem ambiente de integração**: scan rápido → PR Draft para a base, sempre Draft (a pipeline do PR publica na homologação) → confirma o ambiente → QA com evidências → aprovado, troca o destino para a secundária e mergeia. Nunca mergeia na base por esse PR. Ambiente `shared: true`: um card por vez (o build do PR troca o ambiente inteiro), com quem está usando marcado no quadro (`team.board_table`); o PR Draft pode trazer outros cards já na secundária, e o release avisa o QA quais.
   - card com repos dos dois tipos: cada repo no seu caminho; o QA testa uma vez, com tudo no ar.
8. **QA**: roda o roteiro ponta a ponta com vídeo e evidências; teste que falhou ou não rodou fica documentado no card. Ao fim, quem pediu recebe o relato com o link do PR.
   ```yaml
   estado: feature.qa
   dono: qa
   skill: nenhuma
   momento_entra: awaiting_qa | in_validation
   momento_sai: qa_failed | ready_for_prod
   entra: ambiente no ar e confirmado
   sai: roteiro ponta a ponta com vídeo e evidência; PASS vai a feature.release_finish, FAIL vai a qa-fail.report
   próximo: feature.release_finish | qa-fail.report
   ```
9. **Release (fim)**: com PASS de tudo, prepara produção como diz `gitflow.production_path` (ou a seção "Produção" do gitflow do repo): `release-branch` = branch de release por repo só com os commits do card e PR Draft para a base; `promotion-merge` = PR da branch de homologação para a base, com a janela de mudança do humano. Depois, o comentário final único no card do topo.
   ```yaml
   estado: feature.release_finish
   dono: release
   skill: akp-git
   momento_entra: ready_for_prod
   momento_sai: não move
   entra: PASS de tudo no QA
   sai: entrega de produção preparada pelo `gitflow.production_path` do repo (PR Draft, nunca mergeado) e o comentário final único no card do topo
   próximo: feature.prod
   ```
10. **Produção**: fora do fluxo dos agentes, conforme `policies.human_approval`.
   ```yaml
   estado: feature.prod
   dono: humano
   skill: nenhuma
   momento_entra: in_production
   momento_sai: done
   entra: branch de release e comentário final entregues
   sai: publicação e validação em produção, conforme policies.human_approval; agente não executa
   próximo: fim
   ```

**Correção de segurança**: dev da camada → reviewer (que aciona o revisor-seguranca) → release (PR para a secundária, merge, deploy e rescan).

**Knowledge pós-merge**: dev atualiza código e contratos; devops atualiza infra; tech-lead fecha o mapa.

**Mapa sob demanda**: regra única no `akp-analyse`, seção do mesmo nome (gatilho, quem roda, fila de lacunas, clone, fechamento). No fluxo: refinamento marca `Sem análise:` → tech-lead põe a análise como primeira Task → dev roda → tech-lead fecha depois do merge.

## Contrato no ciclo

| Etapa | Quem | O que garante |
|---|---|---|
| Refinamento do card | refinamento | O card já lista as APIs consumidas, cola o contrato da ficha `api:` e marca `Sem análise:`. |
| Implementação | tech-lead → devs | O tech lead fixa o contrato entre camadas e põe a análise dos serviços sem análise como primeira Task; o dev consulta a ficha ao escrever o cliente; destino sem ficha → `akp-analyse` antes de codar. |
| Revisão do PR | reviewer | Confirma contrato e grafo. Achado aqui é retrabalho; a meta é que seja raro. |
| Pós-merge | devs / devops / tech-lead | Devs e devops atualizam aresta e ficha; o tech lead fecha o mapa ("Mapa sob demanda"). Senão o próximo review parte de grafo defasado. |

Regras derivadas: contrato antes do consumo; ficha que falta é levantada antes de codar; corpus atualizado depois de cada merge.

## Resumo do card

Ao terminar a sua parte, cada papel escreve 2 a 4 linhas na sua seção de `{paths.shared}/cards/<KEY-topo>/resumo.md` (cria a pasta e o arquivo pelo modelo `{paths.shared}/cards/_modelo-comentario.md` se não existirem; KEY-topo = topo da árvore no tracker). Só fatos: o que fez, links, decisões, evidências; sem repetir o que já está lá. O release usa esse arquivo para o único comentário final (card do topo, depois do QA PASS de tudo); depois disso, a produção é do humano.

## Status do tracker

Quem faz a ação move na hora, pelos nomes do fluxo do tracker (`.akp/tools/<tracker>/workflow.yml`) (dev começou, aguardando review, em review, aguardando QA, em validação, reprovado, aguardando produção, em produção, concluído, impedimento). O card pai segue a subtarefa mais atrasada e quem o move é o orquestrador, quando todas as subtarefas avançam juntas. Impedimento sempre leva um comentário curto: o que impede, desde quando e o que destrava.

- Repo com ambiente de integração: QA aprova na integração → o card volta para aguardando QA até a promoção; o release move para em validação quando subir na homologação.
- Card na coluna errada para o estado real (PR, ambiente, quadro): o dono da coluna certa move na hora; o orquestrador confere o quadro no resumo diário e avisa o dono.
- Sem acesso a um repo que o card precisa (403/404, sem leitura ou push): impedimento na hora, com o repo e o acesso que falta no bloqueio do quadro, e segue com as outras partes do card. Não contornar (fork, cópia, outra conta, outro agente). Acesso liberado → volta ao status de antes.
