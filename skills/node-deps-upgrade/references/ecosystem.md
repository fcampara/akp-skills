# Ecossistema — inventário de ficheiros

Ler na Fase 7 (plano + ecossistema + baseline). Procurar versões, comandos, flags e plugins **quando o ficheiro existir**. Não inventar path.

Security audit de dependências: ver [security-audit.md](security-audit.md) (Fase 4).
Overrides / resolutions: ver [overrides.md](overrides.md) — revalidar se ainda necessários.
Imagens Docker (`FROM`, `image:`, ARGs): ver [docker-images.md](docker-images.md) — obrigatório na Fase 7.

## Ambiente

- `.nvmrc`
- `.node-version`
- `.tool-versions`
- `volta.json`
- `.npmrc`
- `.pnpmfile.cjs`
- `.pnpmfile.mjs`
- `.yarnrc.yml`

## Workspace

- `package.json`
- `pnpm-workspace.yaml`
- `turbo.json`
- `nx.json`
- `workspace.json`
- `lerna.json`

## TypeScript

- `tsconfig.json`
- `tsconfig.base.json`
- `tsconfig.*.json`

## Docker

- `Dockerfile`
- `Dockerfile.*`
- `**/Dockerfile` (ex. `apps/keycloak/Dockerfile`)
- `docker-compose.yml` / `docker-compose.yaml`
- `compose.yml` / `compose.yaml`
- `.devcontainer/*`
- Procedimento completo de pins/scan: [docker-images.md](docker-images.md)

## CI/CD

- `.github/workflows/*.yml`
- `.gitlab-ci.yml`
- `azure-pipelines.yml`
- `bitbucket-pipelines.yml`
- `circleci/config.yml`
- `buildspec.yml`

## Automação

- `Taskfile.yml`
- `Makefile`
- `Justfile`
- `*.sh`
- `*.ps1`

## Ferramentas

- `eslint.config.*` / `.eslintrc*`
- `prettier.config.*` / `.prettierrc*`
- `vitest.config.*` / `jest.config.*`
- `playwright.config.*` / `cypress.config.*`
- `vite.config.*` / `webpack.config.*` / `rspack.config.*` / `rollup.config.*`

## Referências típicas

- `FROM node:22-alpine`
- `ARG NODE_VERSION` / `ARG TURBO_VERSION`
- `corepack enable` / `corepack prepare`
- `pnpm dlx turbo` / `npm install -g pnpm`
- `turbo prune` / `turbo run` / `nx affected`
- `vite build` / `next build` / `nest build`

## Compatibilidade a validar

Node mínimo; npm / pnpm / Yarn / Bun recomendados; Corepack; Docker; Alpine / Debian; glibc / musl; Turbo; Nx; TypeScript; `engines` do projeto e das dependências atualizadas.
