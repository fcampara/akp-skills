---
id: product:alpha
type: product
service: svc:alpha
domain: platform
label: "alpha: produto"
status: active
confidence: inferred
generated_by: akp-analyse
fonte_analise: analysis:alpha
analyzed_commit: 0a1b2c3d4e5f
analyzed_ref: main
updated: 2026-12-18
validado_por: ""
validado_em: ""
sdg_include: false
---

# alpha (produto)

> Fixture de teste (contexto fictício): divergência pendente. Gerado por `akp-analyse` a partir de `analysis:alpha`.
> Legenda de confiança: 🟢 confirmado no código | 🟡 inferido | 🔴 não encontrado.

## O que é
Recebe os pedidos da loja e avisa as outras áreas quando um pedido novo é criado.

## Quem usa
- Cliente da loja: faz o pedido pelo site.
- Área de entregas: recebe o aviso de pedido novo.

## O que atende
| Jornada ou função | O que a pessoa consegue fazer | Confiança |
|---|---|---|
| Fazer pedido | Registrar um pedido novo | 🟢 |

## Regras de negócio
| ID | Regra | Evidência | Confiança | Validação |
|---|---|---|---|---|
| RALPHA-01 | Quando um pedido é criado, as outras áreas recebem um aviso. | `services/alpha.md`; tópico `orders.created` | 🟢 | Inferido |
| RALPHA-02 | Quando o pedido não tem itens, ele não é registrado. | `analysis:alpha#fluxos` | 🟡 | Inferido |

## O que não faz
- Não cobra o pedido: quem cobra é outra área.

## Dúvidas para produto
| ID | Pergunta | Por que importa | Origem |
|---|---|---|---|
| DALPHA-01 | Pedido sem itens deve mostrar uma mensagem ao cliente? | Define o que o cliente vê no erro | Lacunas da análise |

## Divergências da reanálise
| ID | O que mudou | Estado |
|---|---|---|
| RALPHA-02 | Pedido sem itens agora é registrado | pendente |

## Validação
- Estado: inferido
- Validado por:
- Validado em:
