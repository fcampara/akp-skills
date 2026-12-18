---
id: product:gamma
type: product
service: svc:gamma
domain: platform
label: "gamma: produto"
status: active
confidence: inferred
generated_by: akp-analyse
fonte_analise: analysis:gamma
analyzed_commit: 0a1b2c3d4e5f
analyzed_ref: main
updated: 2026-12-18
validado_por: ""
validado_em: ""
sdg_include: false
---

# gamma (produto)

> Fixture de teste (contexto fictício): gravar como produto/gamma.md (com ficha gamma): RGAMMA-01 repete RALPHA-01 no domínio platform. Gerado por `akp-analyse` a partir de `analysis:gamma`.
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
| RGAMMA-01 | Quando um pedido é criado, as outras áreas recebem um aviso. | `services/gamma.md`; tópico `orders.created` | 🟢 | Inferido |
| RGAMMA-02 | Quando o pedido não tem itens, ele não é registrado. | `analysis:gamma#fluxos` | 🟡 | Inferido |

## O que não faz
- Não cobra o pedido: quem cobra é outra área.

## Dúvidas para produto
| ID | Pergunta | Por que importa | Origem |
|---|---|---|---|
| DGAMMA-01 | Pedido sem itens deve mostrar uma mensagem ao cliente? | Define o que o cliente vê no erro | Lacunas da análise |

## Validação
- Estado: inferido
- Validado por:
- Validado em:
