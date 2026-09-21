# Diagnóstico por evidência, UX e fluxos assíncronos

Detalhe da **Fase 1.6**. Ler em produção, integração externa, timeout, loading infinito, OAuth, ou quando as evidências não fecharem a causa.

## Princípio

> Não confunda hipótese com diagnóstico confirmado.

## Classificação (obrigatória)

| Classificação | Significado | Acção |
|---------------|-------------|--------|
| **Causa raiz confirmada** | Código + teste RED e/ou logs/traces que isolam a **etapa** | Correção definitiva com TDD |
| **Hipótese provável** | Indícios; falta evidência da etapa ou da duração | Não tratar como fato. Observabilidade e/ou mitigação **rotulada** |
| **Inconclusivo** | Dados insuficientes | **Não encerrar.** Consultar observabilidade ([observability-consult.md](observability-consult.md)) |
| **Mitigação preventiva** | Protege enquanto a investigação continua | Separada da correção definitiva |

**Proibido** encerrar com: «Provavelmente o problema é X.»

## Gate — falta de informações

| Pergunta | Se negativa |
|----------|-------------|
| Logs suficientes para o fluxo? | Lacuna de observabilidade |
| Dá para identificar a **etapa** da falha? | Lacuna |
| Há id de correlação? | Lacuna |
| O erro original é preservado? | Lacuna |
| Timeouts identificáveis? | Observabilidade **e** UX |
| Dá para distinguir front / back / integração? | Lacuna |
| Async tem início, progresso, sucesso, falha, timeout, cancelamento? | Lacuna |

Provar que «a API respondeu rápido» **não** confirma a causa da espera do usuário se a etapa seguinte for invisível.

## Evidência

Conta: logs/traces com etapa, duração e resultado; teste RED alinhado; código do caminho; HTTP edge com status/duration (complementar).

Não conta: «faz sentido», «o sub-agente concordou», silêncio nos logs.

## UX — o usuário não pode ficar preso

> O que acontece se esta operação nunca retornar?

Se não houver resposta clara, o fluxo está incompleto (loading, auth, redirect, integração).

## Matriz — fluxos assíncronos

| Cenário | Deve existir |
|---------|--------------|
| Inicia | Estado/evento observável |
| Conclui | Sucesso + duração |
| Falha | Erro categorizado |
| Demora | Timeout |
| Utilizador cancela | Cancelamento / invalidação |
| Integração externa falha | Tratamento + evidência |
| Retry | Estado consistente |
| Resposta antiga chega depois | Não corrompe o estado actual |

Login/OAuth: timeout, cancelamento, concorrência, recuperação, nova tentativa. Copy na língua do overlay/repo.

## TDD vs tipo de trabalho

| Trabalho | TDD? |
|----------|------|
| Correção da causa confirmada | **Sim** |
| Mitigação (timeout, cancel, mensagem) | **Sim** |
| Instrumentação na app | **Sim** (evento/etapa/duração; sem PII) |
| Só IaC/dashboard sem runner (overlay) | **Não** |

## Definition of Done

- Comportamento incorrecto compreendido
- Causa confirmada **ou** incerteza explícita
- Hipóteses não apresentadas como fatos
- Teste do cenário quando aplicável
- Timeout/cancel/retry avaliados
- Utilizador não fica preso indefinidamente
- Observabilidade suficiente ou lacunas documentadas/tratadas
- Sem tokens, cookies, `code` OAuth ou PII desnecessária nos logs
- Próxima ocorrência deve ser diagnosticável (etapa, duração, resultado)
