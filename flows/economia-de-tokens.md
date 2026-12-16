# Economia de tokens

- Modelo pelo `model_tier` do papel (`roles/team.yml`): `reasoning` só onde o raciocínio é o produto; sub-agente de leitura, busca ou resumo no nível `subagent_read`; o raciocínio difícil fica no modelo do papel.
- Trabalho repetitivo (esperar pipeline, extrair, resumir) vai para script do pacote de ferramenta (`tools/<id>/scripts`), não para o modelo. Scripts do time ficam em `{paths.shared}/scripts`, com catálogo e travas no `README.md` de lá (só leitura, não quebrar quem usa, testar, mascarar, registrar). Agentes melhoram os scripts sem pedir ok, dentro das travas do `TOOL.md` ou do catálogo; o orquestrador revisa o histórico na revisão semanal.
- JSON ou log grande nunca é lido bruto: salvar em arquivo e ler o resumo do script.
- Mensagens entre agentes curtas e autossuficientes; nada de broadcast; fan-out só quando compensa; nenhuma etapa repetida sem necessidade.
- Mudança de regra num agente: editar o arquivo de regras dele, sem gastar turno do agente com aviso.
