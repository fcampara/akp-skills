# Melhoria contínua

1. Cada agente registra o que atrapalha, atrasa ou gasta tokens à toa (vai-e-vem com outro agente, espera, retrabalho, falta de informação no handoff, regra confusa, ferramenta falhando) na tabela de melhorias (`team.improvements_table`), com a ferramenta de dados do harness. Sem mensagem ao orquestrador só por isso; mensagem só quando o problema bloqueia um card agora.
   - Campos: agente, tipo (vai-e-vem, espera, retrabalho, falta-de-info, custo-tokens, ferramenta, regra-confusa, outro), problema (1 frase), impacto (baixo, medio, alto), exemplo_card, sugestao (o que mudar e em qual agente).
   - Antes de inserir, procurar problema igual (SELECT por agente e tipo). Se existir, somar 1 em `ocorrencias` e atualizar `atualizado_em`; não criar linha nova. `chave` curta e estável (ex.: `release-qa-sem-url-ambiente`).
2. Ajuste só do próprio procedimento, que não muda nada para outros agentes nem permissões: o agente aplica e marca `aplicada`. O que toca outro papel, o fluxo, permissões ou regras do humano: só registrar; o orquestrador avalia com o humano e edita.
3. Revisão: alto impacto no resumo diário; revisão completa uma vez por semana (segunda-feira), no mesmo resumo. O orquestrador dá opinião técnica e discorda quando a sugestão só move o custo de lugar.
4. **Caminho de volta para o AKP**: toda mudança aplicada em papel, skill, ferramenta ou fluxo → depois de aplicar, o orquestrador pergunta ao humano se leva ao AKP.
   - genérico → `roles/`, `tools/`, `flows/` ou skill, numa branch do engine, com diff mostrado; push e PR só com ok.
   - específico do local → profile ou standards do contexto.
5. **Paridade**: antes de trocar o arquivo de regras de um agente pelo gerado, `scripts/team_parity.py check` tem que passar (nenhuma regra sem destino).
