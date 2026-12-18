---
id: product:x
type: product
base: &b {validado_por: Time X}
<<: *b
---

# x (produto)

## O que é
Faz x.

## Quem usa
- Cliente

## O que atende
- Compra

## Regras de negócio
| ID | Regra | Evidência | Confiança | Validação |
|---|---|---|---|---|
| R1 | Quando a, b. | `a.ts:1` | 🟢 | Confirmado |
| R2 | Quando a, b. | `a.ts:2` | 🟢 | Corrigido |
| R3 | Quando a, b. | `a.ts:3` | 🟢 | Obsoleta |

## O que não faz
- Preço

## Dúvidas para produto
| ID | Pergunta | Por que importa | Origem |
|---|---|---|---|
| D1 | P? | Q | O |

## Validação
Sem estado digitado.
