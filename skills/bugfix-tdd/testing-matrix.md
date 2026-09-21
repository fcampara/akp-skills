# Matriz de testes — escolher o nível mais baixo que reproduz o bug

Os caminhos e comandos vêm do **Gate 0** + overlay. Não copiar `pnpm --filter` de outro repo.

## Camadas

| Camada | Quando | Onde (típico) |
|--------|--------|----------------|
| Unitário | Lógica pura, mapper, helper, use case mockado | `*.spec.ts` / `*_test.go` / `test_*.py` junto ao módulo |
| Integração | Persistência, HTTP real, fila | `*.integration.spec.ts` ou equivalente do repo |
| UI isolada | Render/interação de componente | Runner **já existente** (Jest+RTL, Testing Library, Vitest). Não inventar Cypress CT se o repo não tiver |
| E2E | Fluxo do utilizador / crítico — **depois** do GREEN | Suite E2E do repo se existir |
| IaC / dashboard Cloud | Overlay autoriza skip | **Nenhum teste**; fmt/validate + apply manual |

## Escolha rápida

```
Só alerta/dashboard/Terraform sem runner?
  → zero testes (se overlay/Gate 0 autorizar)

Regra de negócio isolada?
  → unitário

Persistência / query / ID?
  → integração com o double que o repo já usa

Normalização / mapper UI?
  → unitário

Componente isolado?
  → runner de componente do repo (não criar CT novo)

Fluxo crítico no browser?
  → TDD baixo + gate E2E (Fase 3.5)
```

## RED de qualidade

| Bom | Mau |
|-----|-----|
| Mesma falha/mensagem do sintoma | Teste não compila / timeout de setup |
| Falha na linha do comportamento | Falha em mock alheio |

Se o RED não bater com o sintoma, ajustar arrange ou hipótese **antes** do GREEN.

## Como correr

Usar o comando do Gate 0 (package alvo). Prefixar com ferramentas de output compacto **só se existirem** no PATH (ex.: `rtk test`).
