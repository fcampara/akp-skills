# Fluxo: bug

1. **Bug hunter**: reproduz e acha o ponto de quebra (logs, traces, fluxo entre serviços); dossiê em `{paths.shared}/bugs/<id>/` no padrão de relatório de bug (Sintoma, Causa raiz, Por aplicação, Linha do tempo, O que fazer, Critérios de aceite, Não confirmado). Só leitura em produção.
2. **Refinamento**: transforma o dossiê em card (subtarefas por repo).
3. **Tech lead → dev da camada → reviewer**: como em [feature.md](feature.md).
4. **Release**: caminho do repo (com ou sem ambiente de integração).
5. **QA**: reproduz o bug original; agora tem que passar.

Causa conhecida desde o início: pula o passo 1 e vai direto ao tech lead.
