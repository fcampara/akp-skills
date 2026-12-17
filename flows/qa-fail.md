# Fluxo: FAIL do QA

```mermaid
flowchart LR
  report[qa-fail.report] --> cause[qa-fail.cause]
  cause -->|código| contract[feature.contract]
  cause -->|critério errado| refine[feature.refine]
  cause -->|ambiente ou massa| qa[feature.qa]
```

1. **QA** move para o status de reprovado (o fluxo do tracker (`.akp/tools/<tracker>/workflow.yml`)), documenta no card o caso que falhou (passos, esperado, obtido, evidência) e avisa o orquestrador.
   ```yaml
   estado: qa-fail.report
   dono: qa
   skill: nenhuma
   momento_entra: qa_failed
   momento_sai: não move
   entra: teste reprovado no estado feature.qa
   sai: caso que falhou documentado no card (passos, esperado, obtido, evidência) e pasta de evidência em {paths.shared}/qa/<KEY>/<data>/
   próximo: qa-fail.cause
   ```
2. **Bug hunter**: causa-raiz da falha (código, dado, ambiente ou teste errado) a partir da pasta de evidência do QA (`{paths.shared}/qa/<KEY>/<data>/`: vídeo, prints, relatório), com logs e métricas; manda ao tech lead com a evidência e avisa o refinamento se o critério do card estiver errado. O bug hunter não faz verificação pós-deploy de rotina: entra no FAIL do QA ou quando o QA pede leitura de logs e métricas.
   ```yaml
   estado: qa-fail.cause
   dono: bug-hunter
   skill: bugfix
   momento_entra: não move
   momento_sai: não move | blocked
   entra: evidência do QA no card e na pasta de evidência
   sai: causa-raiz escrita; código vai a feature.contract, critério errado a feature.refine, ambiente ou massa grava blocked e, ao destravar, volta a feature.qa
   próximo: feature.contract | feature.refine | feature.qa
   ```
3. **Tech lead**: começa só com o dossiê do bug hunter (causa-raiz já escrita). Corrige pelo fluxo de feature a partir do contrato (dev → reviewer → release); o card reabre. O QA não chama o tech lead no mesmo instante do bug hunter.
4. **Impedido de testar** (ambiente fora ou quebrado, sem massa, sem login ou acesso, deploy não confirmado, dependência de outro time): status de impedimento na hora, movido por quem descobriu. No quadro (`team.board_table`): etapa bloqueado e, no bloqueio, o que impede e quem destrava. O QA documenta o motivo na task (teste que não rodou) e segue pedindo a massa ao bug hunter e testando o que der. Destravou → volta para o status de antes (aguardando QA ou em validação) e o QA é acionado. Quem resolve o ambiente aciona o QA de novo.
5. Todo card movido para impedimento, por qualquer motivo (inclusive falta de acesso a repo), leva na hora, sem pedir ok, um comentário curto no card: o que impede, desde quando e o que destrava (quem ou que ação), sem nomes de pessoas, agentes ou caminhos locais.
6. **PASS**: segue o fluxo (release, fim).
