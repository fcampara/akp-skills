# Imagens Docker — inventário e validação

Obrigatório na Fase 7 (ecossistema). Complementa [ecosystem.md](ecosystem.md)
e o audit de pacotes ([security-audit.md](security-audit.md)).

Bump de `package.json` **sem** alinhar imagens base (Node, Keycloak, Mongo,
Redis, Postgres, …) deixa CVE e drift de runtime fora do ciclo.

## 1. Descobrir pins

Procurar **quando existirem** (não inventar path):

| Fonte | O que extrair |
|-------|----------------|
| `Dockerfile`, `Dockerfile.*`, `**/Dockerfile` | `FROM …`, `ARG *_VERSION`, multi-stage |
| `docker-compose*.yml` / `compose*.yaml` | `image:` |
| `.devcontainer/*` | imagem base do container |
| CI (GitHub Actions, etc.) | `container:`, `image:`, `setup-node` version |
| scripts / Justfile | `docker build --build-arg`, tags locais |

Registar por linha:

- Imagem / ARG (ex. `node`, `quay.io/keycloak/keycloak`, `mongo`)
- Tag ou versão pinada (ex. `24-alpine`, `26.0`, `8.6.3`)
- Ficheiro:linha
- Papel: runtime app | IdP | DB | cache | build-only | local overlay
- Float vs pin: `latest` / major-only (`mongo:8`) / minor (`26.0`) / patch (`8.6.3`) / digest (`@sha256:…`)

## 2. Alinhamento com o projeto Node

Para imagens / ARGs de **Node**:

1. Comparar `ARG NODE_VERSION` (e tags `node:…`) com `.nvmrc` / `engines.node`.
2. Divergência = blocker ou lote de infra obrigatório no Report.
3. Mesmo major em todos os Dockerfiles do monorepo (api/web/keycloak theme)
   salvo justificação documentada.
4. Variante OS (`alpine` vs `bookworm-slim`) — anotar; não unificar à força.

## 3. Catálogo típico a validar

Não assumir que o projeto tem todos. Só os que aparecerem no inventário:

| Família | Exemplos de ref | O que checar |
|---------|-----------------|--------------|
| Node | `node:${NODE_VERSION}-alpine` | major = pin do repo; patch da tag oficial |
| Keycloak / IdP | `quay.io/keycloak/keycloak:${KEYCLOAK_VERSION}` | release notes Quay/Keycloak; breaking de realm/SPI |
| Mongo | `mongo:8` | major support; changelog Docker Hub |
| Postgres | `postgres:18` | major; extensão/compat |
| Redis | `redis:8.6.3` | patch de segurança |
| Build tools | `TURBO_VERSION`, Maven/JDK no stage | alinhar com `package.json` / docs |
| Imagens locais | `<produto>-keycloak:local` | Dockerfile de origem + rebuild após bump de base |

## 4. Descobrir versão disponível

Fontes oficiais (nesta ordem). **Não inventar** tag:

1. Registry / release notes do vendor (Docker Hub, Quay, GitHub Releases)
2. Documentação da imagem oficial
3. Advisory / security bulletin do vendor
4. Se `docker` estiver disponível: `docker pull` + inspect **só leitura**
   (não rebuild de produção sem aprovação)

Ferramentas opcionais de scan (se instaladas no ambiente):

- `docker scout` / `trivy image` / `grype` — registar comando + resultado
- Ausentes → `scan=skipped` + motivo; **não** fingir limpeza

## 5. Regras de bump de imagem

1. Mesmo portão da Fase 9: **Report + aprovação** antes de mudar
   `FROM`, `ARG *_VERSION`, `image:` em compose, ou digest.
2. Preferir **patch/security** dentro do major já adoptado.
3. Major de imagem (Node 22→24, Keycloak 25→26, Postgres 16→18) =
   lote separado + migration notes + plano de rebuild/teste.
4. Tag móvel (`latest`, major-only sem patch) = risco: propor pin mais
   específico ou digest se o projeto já usa pins rígidos noutros sítios.
5. Após bump aprovado: rebuild das imagens afectadas + smoke do serviço
   (health, login IdP, migrate DB se aplicável) — anotar no Report final.
6. Overrides locais (`*:local`) → documentar comando de rebuild do repo
   (ex. `just keycloak-build`); não assumir que compose puxa a base nova sozinho.

## 6. Security vs qualidade

| Sinal | Tratamento |
|-------|------------|
| CVE critical/high na base (fonte vendor ou scanner) | Priorizar no lote Docker; bloquear fecho «seguro» sem mitigação ou aceite |
| Node Dockerfile ≠ `.nvmrc` | Corrigir no mesmo ciclo ou blocker explícito |
| Keycloak minor/major atrás com advisory | Lote IdP separado; não misturar com bump cosmético de ESLint |
| Só float tag, sem CVE conhecida | Débito: «pin recomendado» — não inventar urgência |

## 7. Saída mínima (memória + relatório)

```markdown
### Docker images
| Imagem / ARG | Pin atual | Disponível / alvo | Ficheiro | Alinhado Node? | Scan | Ação |
|--------------|-----------|-------------------|----------|----------------|------|------|
| NODE_VERSION | 24 | 24 (nvmrc 24.15.0) | docker/Dockerfile.api | sim | skipped | manter |
| keycloak | 26.0 | 26.x (quay) | apps/keycloak/Dockerfile | n/a | … | avaliar patch |
| redis | 8.6.3 | 8.6.x | docker/docker-compose.yaml | n/a | … | patch se advisory |
```
