# Validação inteligente (orçamento de tokens)

**Não** correr a suite completa após cada pacote ou cada ficheiro
editado. Isso queima tokens, tempo e não melhora o sinal.

Regra: validar no **fecho de lote** (e no fecho do ciclo), com
**nível por risco**. Dentro do lote: só garantir que o install
fechou.

## Quando validar

| Momento | Validar? | Nível |
|---------|----------|-------|
| Cada pacote / cada edit dentro do lote | **Não** (exceto install falhou a meio) | — |
| Fecho de lote **patch** baixo risco (util, lint format-only) | Sim | **T1 Smoke** |
| Fecho de lote **minor** ou security que fecha advisory | Sim | **T2 Standard** |
| Fecho de lote **major** (framework, runtime, breaking) | Sim | **T3 Full** (do que a baseline listou) |
| Fecho de lote **só Docker** (FROM/image/ARG) | Sim | rebuild + smoke do serviço; T2 no app se Node/base mudou |
| **Fim de todas** as ondas aprovadas | Sim | **T3 Full** + re-audit se houve claim de security |
| Fase 10 (correção após falha) | Sim | repor o **mesmo nível** do lote que partiu |

Baseline (Fase 7): **uma vez** antes do Report. Não repetir baseline
inteira entre lotes.

## Níveis

Escolher comandos que o **repo já tem** (Fase 7). Não inventar stack.
Preferir o sinal **mais barato** que falhe cedo.

| Nível | Objetivo | Exemplo típico (adaptar ao repo) |
|-------|----------|----------------------------------|
| **T0** | Install OK | `pnpm install` / `npm ci` após o lote — sem suite |
| **T1 Smoke** | Regressão óbvia | 1 comando barato: `tsc` **ou** testes do pacote tocado **ou** `lint` — o mais curto da baseline |
| **T2 Standard** | Confiança no lote | typecheck + testes unitários (ou script `test` principal). Lint se o lote tocou ESLint/Biome |
| **T3 Full** | Portão de fecho | Suite que a baseline gravou (`build`, `test`, `lint`, `validate`/`check` se existirem) |

### Re-audit (pacotes)

- **Sim** no fecho de lote security-driven ou lote que prometeu fechar advisory.
- **Não** após bump cosmético (prettier, types sem advisory).
- **Sim** uma vez no fecho do ciclo se qualquer onda tocou security.

### Docker

- Rebuild/smoke **só** se o lote alterou Dockerfile/compose/ARG/imagem.
- Não rebuildar Keycloak porque subiu `eslint`.

## Matriz risco → nível mínimo

| Conteúdo do lote | Mínimo |
|------------------|--------|
| Só patch transitive / types / prettier | T1 |
| Minor de lib isolada | T1 ou T2 se API pública |
| Lint/formatter major config | T2 (lint + tsc) |
| Framework (Next, Nest, Angular, …) major/minor | T3 |
| Node engines / imagem Node | T3 + smoke Docker se aplicável |
| Keycloak / DB / Redis imagem | rebuild + smoke IdP/DB; T2 app se client drivers mudaram |
| `audit fix` / overrides | T2 + re-audit |

Subir de nível se o lote misturar categorias — usar o **máximo**
aplicável.

## Higiene de tokens (obrigatória)

1. **Não colar logs inteiros** no chat/memória. Guardar: comando, exit
   code, duração, **≤30 linhas** de erro (ou path de log se o repo
   gerar `validation.log`).
2. Se existir **`rtk`** no PATH (`rtk test`, `rtk lint`, `rtk tsc`,
   `rtk err`): preferir — filtra sucesso e reduz contexto.
3. Monorepo: filtrar ao pacote afectado (`pnpm --filter …`) quando o
   lote for localizado; full monorepo só em T3 ou major transversal.
4. **Respeitar regras do projeto** se proibirem o agente de correr
   `tsc`/`lint`/`validation` (ex. portão do operador): no Report
   marcar `gate=operator` e listar os comandos para o humano; não
   inventar bypass. Smoke mínimo = install + o que as rules
   permitirem.
5. Não reexecutar comando que já passou no **mesmo** lote sem mudança
   nova.
6. Análise (Fases 1–8): **não** correr suite só para «ver»; baseline
   uma vez basta.

## Anti-padrões de validação

- `pnpm validation` / CI completo após cada `ncu -u` de um pacote
- Rebuild de todas as imagens Docker a cada lote de npm
- Re-audit após cada patch irrelevante
- Colar output de 5k linhas no transcript
- Tratar «falha pré-existente da baseline» como regressão do lote
  (comparar com baseline; só delta novo conta)

## No Report / memória

Por lote aprovado:

```markdown
### Lote N — validação
- Nível: T1|T2|T3
- Comandos: …
- Resultado: pass/fail (exit …)
- Re-audit: sim/não → contagens
- Docker rebuild: sim/não
- Notas: falhas = baseline | regressão nova
```
