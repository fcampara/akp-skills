---
id: product:alpha
type: product
service: svc:alpha
domain: payments
label: "alpha: produto"
status: active
confidence: inferred
generated_by: akp-analyse
fonte_analise: analysis:alpha
analyzed_commit: 0000000a
analyzed_ref: main
updated: 2026-12-18
validado_por: ""
validado_em: ""
sdg_include: false
---

# alpha (produto)

> Casos de borda do viewer (fictício), no formato da SPEC §2. Não é dado do corpus. O alpha.md real é cópia do mini_docs do backend.
> Legenda de confiança: 🟢 confirmado no código | 🟡 inferido | 🔴 não encontrado.
> Estado: **inferido do código, produto ainda não confirmou** (derivado, não editar).

## O que é
Recebe o pedido de pagamento da loja e avisa quando o pagamento foi aceito.

## Quem usa
- Cliente da loja: paga o pedido no fim da compra.
- Atendimento: consulta se um pagamento foi aceito.

## O que atende
| Jornada ou função | O que a pessoa consegue fazer | Confiança |
|---|---|---|
| Pagamento do pedido | Pagar com cartão | 🟢 |
| Consulta de pagamento | Ver se o pagamento foi aceito | 🟡 |

## Regras de negócio
| ID | Regra | Evidência | Confiança | Validação |
|---|---|---|---|---|
| RALPHA-01 | Quando o pagamento é aceito, o pedido passa para **pago** e a loja é avisada. | `src/pay.ts:approve` | 🟢 | Inferido |
| RALPHA-02 | Quando o cartão é recusado, a pessoa vê a mensagem e pode tentar de novo. | `src/pay.ts:42` | 🟡 (só um lado da integração foi lido) | Confirmado |
| RALPHA-03 | Pagamento por boleto deixa o pedido em espera por 3 dias. | `analysis:alpha#7` | 🔴 | Obsoleta |
| RALPHA-04 | Quando o valor passa do limite, o pagamento é dividido \| em duas cobranças. | `src/limit.ts:split` | 🟡 | Talvez |

Regras que valem para o domínio inteiro ficam no README do domínio.

## O que não faz
- Calcular o preço do pedido: quem faz é o serviço da loja.

## Dúvidas para produto
| ID | Pergunta | Por que importa | Origem |
|---|---|---|---|
| DALPHA-01 | O boleto ainda é aceito? | Define se RALPHA-03 volta a valer | Apêndice da análise, item 2 |

Ver também: conceitos do domínio `payments`.

## Divergências da reanálise
| ID | O que mudou | Estado |
|---|---|---|
| RALPHA-03 | Não encontrada na reanálise | pendente |

## Validação
- Estado: derivado das linhas de "Regras de negócio".
- Validado por:
- Validado em:
- Comentários: primeira rodada ainda não marcada.
- Como confirmar: troque `Inferido` por `Confirmado` (ou `Corrigido`) e atualize `validado_por` e `validado_em`.
