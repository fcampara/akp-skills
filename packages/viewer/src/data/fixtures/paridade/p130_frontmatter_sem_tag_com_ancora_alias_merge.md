---
id: product:x
type: product
a: 1
b: [x, 2024-01-01]
c: {d: e}
<<: {f: g}
h: &k v
i: *k
j: ~
k: yes
l: 0o17
? m
: n
o: |
  x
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
| R2 | Quando a, b. | `a.ts:2` | 🟢 | Inferido |

## O que não faz
- Preço

## Dúvidas para produto
| ID | Pergunta | Por que importa | Origem |
|---|---|---|---|
| D1 | P? | Q | O |

## Validação
- Estado: inferido
