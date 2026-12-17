# Lente: falha silenciosa e estado impossível

Adaptado de affaan-m/ECC@9e53ece (agents/silent-failure-hunter.md,
java-reviewer.md e type-design-analyzer.md), licença MIT.

Falha que não aparece vira dado errado em produção, sem alerta.

## O que procurar
| Padrão | Por que quebra | Severidade típica |
|---|---|---|
| `catch {}` ou `catch` que só loga e segue | o erro some; o chamador acha que deu certo | obrigatório |
| erro convertido em `null`, `[]`, `0` ou "sem resultado" | falha vira ausência de dado; métrica e tela mentem | obrigatório (Critical se for dinheiro, pedido ou dado do cliente) |
| `.catch(() => default)` ou fallback que esconde a causa | o próximo passo falha longe da origem | obrigatório |
| classificação larga de erro (`status < 500`, `catch (Exception)`) | junta casos de natureza diferente (bloqueio, sessão, limite, negócio) | obrigatório quando o resultado muda tela, métrica ou cobrança |
| re-throw genérico, stack perdida, mensagem sem contexto | diagnóstico no log fica impossível | Consider |
| `async` sem `await` nem `.catch`, promise solta sem intenção marcada | erro vira unhandled rejection ou some | obrigatório |
| I/O de rede, banco ou arquivo sem timeout | um parceiro lento trava a thread ou o pod | obrigatório em caminho de requisição |
| várias escritas sem transação ou compensação | falha no meio deixa estado parcial | obrigatório |
| mutação sem chave de idempotência em retry, fila ou webhook | retry duplica pedido, cobrança ou e-mail | Critical se cobra ou cria pedido |
| transição de estado sem guarda (ex.: cancelar pedido já pago) | estado inválido persistido | obrigatório |
| tipo que permite estado impossível (`loading` e `error` juntos, campos opcionais que dependem um do outro) | código trata combinação que não deveria existir | Consider; obrigatório se já há bug |

## Como confirmar
- Siga o valor de erro até onde ele vira tela, métrica, resposta ou persistência.
- Diga qual entrada concreta (status, exceção, timeout) cai no ramo errado.
- Correção mínima: separar o caso, propagar o erro ou registrar com contexto.
  Peça o teste do caso de erro, não só do caminho feliz.

## Não aponte
- Fallback documentado e intencional,
  quando o comentário ou o padrão do repo diz que é de propósito.
- `catch` que trata, registra com contexto e devolve erro tipado.
