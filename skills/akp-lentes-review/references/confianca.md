# Lente: portão de confiança

Adaptado de affaan-m/ECC@9e53ece (agents/code-reviewer.md, "Pre-Report Gate" e
"Common False Positives"), licença MIT.

Achado sem evidência e severidade inflada tiram a confiança do time na review
mais rápido do que um achado perdido.

## As 4 perguntas (para cada achado)
1. **Cito a linha?** Arquivo e linha. Achado vago ("em algum lugar da camada X") sai.
2. **Descrevo a falha concreta?** Entrada, estado e resultado ruim. Sem gatilho
   nomeado é casamento de padrão, não review.
3. **Li o entorno?** Chamador, import, teste, `try/catch` ou guarda de tipo um
   nível acima. Muito achado aparente já está coberto ali.
4. **A severidade se defende?** Ver a régua abaixo.

Resposta "não" ou "não sei" em qualquer uma: rebaixa ou corta.

## Régua de severidade
- **Critical** pede as 3 provas: o trecho exato; o cenário de falha (entrada,
  estado, resultado); e por que a proteção que já existe (tipo, validação,
  `try/catch`, padrão do framework) não pega. Faltou uma: no máximo obrigatório.
- **obrigatório** pede cenário de falha com evidência na entrada que você leu.
- **Suposição sobre o que não está na entrada** (versão instalada, arquivo fora
  do diff, config de ambiente) não é obrigatório: vira pergunta na seção
  "Não verificável", com o que confirmar e onde. Só sobe para obrigatório se
  você ler a fonte e confirmar a falha.
- Melhoria sem defeito (outro jeito de escrever, robustez extra, teste
  desejável num caminho já protegido) é Consider ou Nit, nunca obrigatório.

## Review limpa é válida
Diff pequeno, coerente com o padrão do repo e sem falha demonstrável: o
veredito é Approve, com zero ou poucos Consider. Não fabrique achado para
justificar a review. Consider especulativo e "e se" sem gatilho são o defeito
número um de revisor por IA.

## Consolidar
Mesmo problema em vários pontos é um achado com a lista de linhas, não N achados.
No máximo 3 Consider por review; escolha os de maior impacto.

## Falsos positivos comuns (não aponte sem evidência específica)
- "Falta tratar erro" numa chamada cujo erro já é tratado pelo chamador, por
  middleware, error boundary ou `try/catch` de fora.
- "Falta validar entrada" em função interna cujos chamadores já validam. Siga
  pelo menos um chamador antes de apontar.
- "Número mágico" em status HTTP, `1000` ms, índice `0`/`-1`, constante local óbvia.
- "Função longa" em `switch` exaustivo, objeto de config, tabela de teste.
- "Possível null" quando a linha anterior ou um `if` já estreita o tipo.
- "Falta await" em chamada de propósito solta (log, métrica, fila) marcada com
  comentário ou `void`.
- "Valor fixo" em fixture de teste, exemplo ou doc.
- Teatro de segurança: `Math.random()` fora de cripto (jitter, amostragem).

Antes de apontar, pergunte: um sênior deste time mudaria isso na review? Se não, corte.

## O portão não corta defeito real
O portão tira ruído, não rebaixa falha que a entrada mostra. Antes de aprovar:
- **O contrato vem do pedido ou do card, não do código.** Comentário, nome de
  tipo ou teste do próprio MR que descreve o comportamento não prova que ele está
  certo. Compare cada regra do pedido com o que o código faz; divergência é
  achado (Spec ou Correção), mesmo que o código esteja "coerente consigo mesmo".
- **Erro tratado como sucesso ou vazio** (faixa de status, exceção ou timeout que
  vira "sem resultado") com efeito que o pedido nomeia é obrigatório, não Consider.
- Na dúvida entre "intencional" e "defeito" com o pedido dizendo outra coisa,
  o veredito não é Approve: pede a confirmação como obrigatório.

## Antes de revisar
Pipeline vermelho ou conflito de merge: devolve pedindo a correção, sem review
completa (o diff ainda vai mudar).
