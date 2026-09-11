# Fase 7 — inventário de ficheiros do ecossistema

Ler na Fase 7. Procurar versões, comandos, flags e plugins **quando o ficheiro existir**. Não inventar path.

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
- `docker-compose.yml` / `docker-compose.yaml`
- `compose.yml` / `compose.yaml`
- `.devcontainer/*`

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
