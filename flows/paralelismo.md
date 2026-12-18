# Paralelismo

- Trabalho independente dentro do estado atual vai ao mesmo tempo (ex.: tech lead implementa enquanto o QA escreve o roteiro; bug hunter investiga enquanto o devops olha o ambiente). O próximo estado espera o critério de saída do fluxo. Dev não abre antes do contrato. Correção de FAIL não abre antes da causa-raiz.
- Vários cards: cada um no seu fluxo, em paralelo.
- Cards que tocam o mesmo código: decisão técnica, não vai ao humano. Dono: `tech-lead`; o `orquestrador` decide se ele não estiver no card.
  - Repos ou pastas disjuntos → paralelo, um sub-agente por repo.
  - Mesmo arquivo ou função → em série, na ordem das dependências, ou unificar numa branch e numa entrega quando mudam juntos e sobem juntos.
  - Registrar a decisão no `DECISIONS.md` do card e avisar no resumo.
  - Ao humano só a prioridade de negócio: qual entrega sai primeiro quando o prazo não cabe.
- Dentro do agente, sub-agentes em paralelo:

| Papel | Fan-out por | Fica em série |
|---|---|---|
| refinamento | repo (leitura) e card | perguntas ao humano, num questionário só |
| tech-lead / devs | repo (só com 2+ repos) | contrato antes do consumo |
| reviewer | eixo (standards, spec, mudanças, segurança) e repo | parecer final |
| devops | repo (PRs) e serviço (diagnóstico) | nada |
| release | repo (cherry-pick, PR, pipeline, versão; só com 2+ repos) | dependência real de subida; QA só com tudo no ar |
| qa | leitura, preparação por serviço, grupos de casos | vídeo completo e etapa final da compra/fluxo |
| bug-hunter | fonte (logs, métricas, saúde das aplicações) e serviço | dossiê |

- refinamento: card com vários repos → um sub-agente por repo, só leitura, para levantar código, contratos e knowledge; cada um devolve o que existe, o que muda, dependências e dúvidas; o papel junta e escreve AGENT.md/TASKS.md/contrato. Vários cards → um sub-agente por card na leitura inicial (tracker, pasta da atividade, knowledge); o refinamento final e as perguntas ficam com o papel.
- Espera longa (pipeline, deploy, scan, publicação > ~3 min): nada de sleep nem polling em primeiro plano, e sub-agente não fica parado esperando pipeline. A checagem roda em segundo plano (polling da API a cada 30-60 s, terminando quando o job acaba ou falha e imprimindo repo, job, status e próximo passo); o agente anota no quadro o que espera e encerra o turno; o fim do comando o acorda. Mais de 2 h ou à espera de pessoa: evento do harness. Vale para todo papel que espera job.
- Nunca dois sub-agentes no mesmo repo, conta ou carrinho. Sub-agente não fala com outros agentes, não escreve no tracker, não toca produção e, quando é de leitura, não mexe em código.
