# Replay: testar uma regra antes de adotar

Base: Propose–Probe–Compose do Harness² (google-research/harness2), adaptado para papéis com efeito colateral. Usado pelos itens 6 a 10 de [melhoria-continua.md](melhoria-continua.md) quando uma lição ou melhoria pede "testar antes".

## Caso de replay

Um caso é um trabalho já encerrado, congelado para rodar de novo **só lendo**.

- Onde: `{context_root}/.akp/replay/<papel>/<chave>/` (`chave` = a mesma da lição ou da melhoria).
- `CASO.md` (modelo em `templates/replay/CASO.md`): papel, pedido original (o brief que o papel recebeu), contraste observado (o que deu errado e o trecho que mostra), o que a saída precisa ter para contar como melhor, e o que o probe não pode fazer.
- `entrada/`: cópia dos arquivos que o papel leu (card, DECISIONS, diff do MR, trecho de log). Cópia, não link: o original muda.
- Quem cria: o papel que registra a lição (item 6), na mesma hora, quando a evidência é reaproveitável. Sem entrada reaproveitável, a lição fica sem caso e só o A/B em cards reais decide.
- Nada de segredo, token, dado de cliente ou nome de pessoa na entrada.

## Ciclo (um por mudança proposta)

1. **Propor**: duas variações independentes da regra, cada uma de um ângulo:
   - `inv`: como o papel trabalha (ordem de passos, ferramenta, script, checagem).
   - `dom`: o que um especialista sabe (contrato do artefato, regra de decisão, skill).
   - `keep-base` vale como proposta.
   - Forma pela ordem do item 7 de melhoria-continua.
2. **Testar**: para cada versão (base, `inv`, `dom`), um sub-agente de leitura recebe o arquivo de regras daquela versão + `CASO.md` + `entrada/` e produz a saída do papel. Regras do probe:
   - só leitura: sem tracker, git remoto, deploy, Consul, mensagem a pessoas ou agentes;
   - papel com efeito colateral (release, devops, qa) roda em modo plano: descreve o que faria, não faz;
   - um caso por vez; mesmo modelo nas três versões.
3. **Comparar às cegas**: `scripts/replay_blind.py pack` embaralha as saídas com ids anônimos; outro sub-agente de leitura escolhe a melhor só com `CASO.md` e as saídas, sem saber qual veio da base. Escolher a base é resultado válido. `replay_blind.py reveal` mostra o mapa depois.
4. **Compor**: a versão final junta o que cada variação mostrou de melhor (pode ser só uma, ou nenhuma).
5. **Registrar**: na linha da melhoria (`team.improvements_table`), por componente mudado: `veredito` (`ajudou`, `piorou`, `sem-efeito`, `confundido`) e a evidência (id do caso e o trecho que difere). Um caso só sustenta confiança `media` no máximo; `alta` pede dois casos ou um caso mais cards reais.
6. **Aplicar**: pelo item 2 ou 4 de melhoria-continua (paridade, ok do humano quando toca outro papel).

## Custo

- Rodar replay só para lição `alto` impacto ou `ocorrencias` >= 2. O resto espera o A/B natural dos próximos cards.
- Teto por ciclo: 3 versões x 1 caso + 1 juiz. Mais casos só se o primeiro der `confundido`.
