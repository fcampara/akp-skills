# Fluxo: feature

```mermaid
flowchart LR
  R[refinamento] --> TL[tech-lead: contrato]
  TL -->|gatilho técnico| RP[revisão do plano: revisor-mudancas + revisor-seguranca]
  TL --> D[dev-backend / dev-frontend]
  RP --> D
  D --> RV[reviewer]
  RV --> TLI[tech-lead: integração]
  TLI --> REL[release]
  REL --> QA[qa]
  QA -->|PASS| REL2[release: branch de release + comentário final]
  QA -->|FAIL| BH[bug-hunter] --> TL
```

## Passos

1. **Refinamento**: card pronto para dev (atividades, critérios de aceite, repos, `Gatilhos técnicos:`). Dúvidas ao humano num questionário só.
2. **Tech lead**: recebe a demanda técnica; contrato entre camadas antes de qualquer consumo, mais as notas técnicas ao QA; divide por repo entre os devs.
3. **Revisão do plano** (depois do contrato e antes dos devs, só com gatilho marcado no refinamento em `Gatilhos técnicos:` do TASKS.md): revisor-mudancas sempre; revisor-seguranca com gatilho de segurança; achados viram passos no TASKS.md; uma rodada; o reviewer fica fora.
4. **Devs**: um sub-agente por repo quando há 2+ repos; testes e playbook de segurança ao escrever.
5. **Reviewer**: uma review por repo, eixos em paralelo (standards, spec, mudanças, segurança). Todo PR: o reviewer aciona o revisor-seguranca, que revisa o diff pelo playbook e pelos arquivos de CWE. Ajustes, se houver, voltam ao dev.
6. **Tech lead (integração)**: confere o contrato ponta a ponta e passa ao release com a ordem de subida. O release cuida de todos os repos (PR, merge, deploy, cherry-pick, branch de release).
7. **Release**, conforme `environments` de cada repo:
   - **com ambiente de integração**: PR para a secundária → merge → deploy de integração → confirma o ambiente → QA → promoção como diz o gitflow do repo (`standards/gitflow/<repo>.md`, seção "Promoção": automática ou com ok humano; sem definição, perguntar ao humano e gravar) → cherry-pick só do card para a branch do ambiente de homologação → scan rápido → deploy → QA. Na homologação, vários cards juntos valem (cherry-pick só dos commits de cada card).
   - **sem ambiente de integração**: scan rápido → PR Draft para a base, sempre Draft (a pipeline do PR publica na homologação) → confirma o ambiente → QA com evidências → aprovado, troca o destino para a secundária e mergeia. Nunca mergeia na base por esse PR. Ambiente `shared: true`: um card por vez (o build do PR troca o ambiente inteiro), com quem está usando marcado no quadro (`team.board_table`); o PR Draft pode trazer outros cards já na secundária, e o release avisa o QA quais.
   - card com repos dos dois tipos: cada repo no seu caminho; o QA testa uma vez, com tudo no ar.
8. **QA**: roda o roteiro ponta a ponta com vídeo e evidências; teste que falhou ou não rodou fica documentado no card. Ao fim, quem pediu recebe o relato com o link do PR.
9. **Release (fim)**: com PASS de tudo, branch de release por repo (só os commits do card, PR Draft para a base) e o comentário final único no card do topo.
10. **Produção**: fora do fluxo dos agentes, conforme `policies.human_approval`.

**Correção de segurança**: dev da camada → reviewer (que aciona o revisor-seguranca) → release (PR para a secundária, merge, deploy e rescan).

**Knowledge pós-merge**: dev atualiza código e contratos; devops atualiza infra.

## Contrato no ciclo

| Etapa | Quem | O que garante |
|---|---|---|
| Refinamento do card | refinamento | O card já lista as APIs consumidas e cola o contrato da ficha `api:`. |
| Implementação | tech-lead → devs | O tech lead fixa o contrato entre camadas; o dev consulta a ficha ao escrever o cliente; destino sem ficha → `akp-analyse` antes de codar. |
| Revisão do PR | reviewer | Confirma contrato e grafo. Achado aqui é retrabalho; a meta é que seja raro. |
| Pós-merge | devs / devops | Atualiza aresta e ficha no corpus, senão o próximo review parte de grafo defasado. |

Regras derivadas: contrato antes do consumo; ficha que falta é levantada antes de codar; corpus atualizado depois de cada merge.

## Resumo do card

Ao terminar a sua parte, cada papel escreve 2 a 4 linhas na sua seção de `{paths.shared}/cards/<KEY-topo>/resumo.md` (cria a pasta e o arquivo pelo modelo `{paths.shared}/cards/_modelo-comentario.md` se não existirem; KEY-topo = topo da árvore no tracker). Só fatos: o que fez, links, decisões, evidências; sem repetir o que já está lá. O release usa esse arquivo para o único comentário final (card do topo, depois do QA PASS de tudo); depois disso, a produção é do humano.

## Status do tracker

Quem faz a ação move na hora, pelos nomes do fluxo do tracker (`.akp/tools/<tracker>/workflow.yml`) (dev começou, aguardando review, em review, aguardando QA, em validação, reprovado, aguardando produção, em produção, concluído, impedimento). O card pai segue a subtarefa mais atrasada e quem o move é o orquestrador, quando todas as subtarefas avançam juntas. Impedimento sempre leva um comentário curto: o que impede, desde quando e o que destrava.

- Repo com ambiente de integração: QA aprova na integração → o card volta para aguardando QA até a promoção; o release move para em validação quando subir na homologação.
- Card na coluna errada para o estado real (PR, ambiente, quadro): o dono da coluna certa move na hora; o orquestrador confere o quadro no resumo diário e avisa o dono.
- Sem acesso a um repo que o card precisa (403/404, sem leitura ou push): impedimento na hora, com o repo e o acesso que falta no bloqueio do quadro, e segue com as outras partes do card. Não contornar (fork, cópia, outra conta, outro agente). Acesso liberado → volta ao status de antes.
