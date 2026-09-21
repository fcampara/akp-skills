# Consulta de observabilidade (Fase 1.6)

Quando o diagnóstico **não** isola a etapa, despachar um especialista **antes** de encerrar ou inventar a causa.

## Playbook

1. Overlay / workspace: `.cursor/agents/reviewers/observability.md` (ou skill wrapper do repo)
2. Se **não** existir: `generalPurpose` (ou raciocínio em voz alta) com as perguntas do [evidence-diagnosis.md](evidence-diagnosis.md)

## Obrigatório se

- Classificação **inconclusivo** ou **hipótese provável** sem evidência da etapa
- Qualquer pergunta do gate «falta de informações» negativa no ponto relevante
- Async/integração sem início **e** fim com duração
- Utilizador preso (loading / redirect / OAuth) e os logs não dizem a etapa

**Não** obrigatório se a causa está confirmada (RED alinhado, stack + código).

## Prompt (modelo)

```text
Consulta de observabilidade (read-only).
Sintoma: …
Janela/serviço/hosting: … (ids do overlay, não inventar)
Evidência já vista: …
Código relevante: paths
Restrições: não editar; não logar PII.
Entregar: STATUS SUFICIENTE|INSUFICIENTE; lacunas; eventos a adicionar;
  correlação ponta a ponta; o que diagnosticará a próxima ocorrência.
```

Pode correr em paralelo com o consultivo da Fase 1.5 (fronteiras distintas).

## Incorporar

1. Validar lacunas no código
2. STATUS INSUFICIENTE → instrumentação (e UX se a matriz async falhar) entra no bugfix, **com TDD** (excepto IaC skip)
3. Documentar no diagnóstico o que foi pedido / implementado / só documentado
