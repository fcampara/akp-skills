# AKP Viewer Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Mover o canvas CERC para `akp/packages/viewer`, servir um contexto por processo via middleware `/knowledge`, e apagar `context/cerc/viewer` só depois do app novo abrir o grafo CERC.

**Architecture:** Extração mecânica do app React (XYFlow + Elk). Costuras novas: `resolveContextRoot` (mesma ordem do Python), `handleKnowledgeRequest` (disco do contexto), hubs/famílias derivados dos `attrs` dos nós. Sem `sync-graph`, sem skill, sem seletor multi-contexto.

**Tech Stack:** Node 24 (fnm + `.nvmrc`), Vite 7, React 19, Vitest 3, `@xyflow/react`, `elkjs`, `yaml`. Python 3 + pytest só na Task 1 (`build_graph.py`).

## Global Constraints

- Extração mecânica: não reescrever Focus/Elk além das costuras listadas.
- Zero nome de empresa em `packages/viewer` (`rg -i 'cerc|depositaria|cerc2-'` = zero hits em `src/`, `scripts/`, `index.html`, `vite.config.*`).
- Um contexto por processo; `--context` → `AKP_CONTEXT` → `~/.akp/config.yml`.
- Node **não** spawna Python para resolver contexto.
- Sem `src/data/generated/`, sem `sync-graph`.
- Porta **5177**. Node 24. `eval "$(fnm env)" && fnm use` antes de qualquer `npm`.
- Se a regra local exigir comentar `.nvmrc` no `npm install`, comentar, instalar, **descomentar** — não commitar comentado.
- Idioma PT-BR em copy de UI e mensagens de erro.
- Dois git: Tasks 1–7 em `~/projects/akp`; Tasks 8–9 em `~/projects/context/cerc`. Não misturar.
- Não apagar `context/cerc/viewer` antes do aceite humano da Task 8.
- Vitest **não** pode chamar `process.exit(1)` no `vite.config` (`VITEST=true` → skip resolve de contexto).

---

## File map

| Path | Responsabilidade |
|---|---|
| `skills/akp-knowledge/scripts/build_graph.py` | `ATTR_PROMOTE` inclui `hub`, `role` |
| `skills/akp-knowledge/contracts/frontmatter.md` | Documenta `hub` / `role` |
| `packages/viewer/src/server/resolveContextRoot.ts` | Path do corpus |
| `packages/viewer/src/server/handleKnowledgeRequest.ts` | GET graph JSON + markdown (puro, testável) |
| `packages/viewer/src/server/knowledgePlugin.ts` | Vite `configureServer` + `configurePreviewServer` |
| `packages/viewer/src/data/hubs.ts` | Só `attrs.hub` / `role === 'egress'` |
| `packages/viewer/src/data/graph.ts` | Fetch + famílias de cloud genéricas |
| `packages/viewer/src/data/markdown.ts` | Fetch `/knowledge/doc?source=` |
| `packages/viewer/src/data/nodeTypes.ts` | `NODE_TYPES` (const) |
| `packages/viewer/src/App.tsx` | Boot async + tela “grafo indisponível” |
| `packages/viewer/vite.config.ts` | Resolve contexto, plugin, `define` de `EDGE_TYPES` |
| `scripts/verify.sh` | `rg` de nomes de empresa |
| `context/cerc/docs/architecture/topics/depositaria.async-output.topic.md` | `hub: true` |
| `context/cerc/viewer/` | Apagado na Task 9 |

---

### Task 1: Promover `hub` e `role` no grafo

**Files:**
- Modify: `skills/akp-knowledge/scripts/build_graph.py` (`ATTR_PROMOTE`)
- Modify: `skills/akp-knowledge/contracts/frontmatter.md` (campos opcionais da tabela de atributos operacionais)
- Modify: `skills/akp-knowledge/scripts/tests/test_build_graph_catalog.py`

**Interfaces:**
- Consumes: `promote_attrs(fm)` já existente
- Produces: `nodes[id].attrs.hub` (bool) e `nodes[id].attrs.role` (str) quando presentes no frontmatter

- [ ] **Step 1: Write the failing test**

Acrescentar no fim de `skills/akp-knowledge/scripts/tests/test_build_graph_catalog.py`:

```python
def test_promote_hub_and_role(tmp_path: Path, monkeypatch) -> None:
    path = tmp_path / "topic.md"
    path.write_text(
        """---
id: topic:out
type: topic
domain: platform
label: out
status: active
confidence: validated
hub: true
role: egress
---
""",
        encoding="utf-8",
    )
    nodes: dict[str, dict] = {}
    edges: dict[str, dict] = {}
    monkeypatch.setattr(bg, "DOCS", tmp_path)
    bg.ingest_entity_file(path, nodes, edges, include_md_related=False)
    assert nodes["topic:out"]["attrs"]["hub"] is True
    assert nodes["topic:out"]["attrs"]["role"] == "egress"
```

- [ ] **Step 2: Run test to verify it fails**

```bash
cd ~/projects/akp/skills/akp-knowledge/scripts
python3 -m pytest tests/test_build_graph_catalog.py::test_promote_hub_and_role -v
```

Expected: FAIL (`hub` / `role` ausentes de `attrs`).

- [ ] **Step 3: Write minimal implementation**

Em `ATTR_PROMOTE` (logo após `"sdg_include"`), incluir `"hub"` e `"role"`.

Em `frontmatter.md`, na tabela “Atributos operacionais”, adicionar:

```
| `hub` | `true` = tópico/nó é sink no Focus (BFS não expande consumidores) |
| `role` | `egress` = mesmo efeito que `hub: true` no viewer |
```

- [ ] **Step 4: Run test to verify it passes**

```bash
cd ~/projects/akp/skills/akp-knowledge/scripts
python3 -m pytest tests/test_build_graph_catalog.py::test_promote_hub_and_role -v
```

Expected: PASS

- [ ] **Step 5: Commit**

```bash
cd ~/projects/akp
git add skills/akp-knowledge/scripts/build_graph.py \
        skills/akp-knowledge/contracts/frontmatter.md \
        skills/akp-knowledge/scripts/tests/test_build_graph_catalog.py
git commit -m "$(cat <<'EOF'
feat: promover hub e role do frontmatter para o grafo

O viewer Focus corta fan-out só com attrs no JSON, não com allowlist.
EOF
)"
```

---

### Task 2: `resolveContextRoot` no pacote viewer

**Files:**
- Create: `packages/viewer/package.json`
- Create: `packages/viewer/.nvmrc` (conteúdo: `24`)
- Create: `packages/viewer/src/server/resolveContextRoot.ts`
- Create: `packages/viewer/src/server/resolveContextRoot.test.ts`
- Create: `packages/viewer/vite.config.ts` (mínimo, só Vitest — plugin na Task 3)
- Create: `packages/viewer/tsconfig.json`, `tsconfig.app.json`, `tsconfig.node.json`
- Modify: `package.json` (raiz) — script `"viewer"`

**Interfaces:**
- Consumes: nada
- Produces:
  - `export class ContextRootError extends Error`
  - `export function parseContextArgv(argv: string[]): string | undefined`
  - `export function expandUser(p: string): string`
  - `export function resolveContextRoot(opts: { cli?: string; env?: NodeJS.ProcessEnv; registryPath?: string; readFile?: (path: string) => string; existsDir?: (path: string) => boolean }): string`

- [ ] **Step 1: Scaffold do pacote**

`packages/viewer/package.json`:

```json
{
  "name": "akp-viewer",
  "private": true,
  "version": "0.1.0",
  "type": "module",
  "scripts": {
    "dev": "vite",
    "build": "tsc -b && vite build",
    "preview": "vite preview",
    "test": "vitest run",
    "test:watch": "vitest"
  },
  "dependencies": {
    "@xyflow/react": "^12.8.2",
    "elkjs": "^0.10.0",
    "react": "^19.1.0",
    "react-dom": "^19.1.0",
    "yaml": "^2.8.0"
  },
  "devDependencies": {
    "@types/node": "^24.0.0",
    "@types/react": "^19.1.0",
    "@types/react-dom": "^19.1.0",
    "@vitejs/plugin-react": "^4.5.0",
    "typescript": "~5.8.0",
    "vite": "^7.0.0",
    "vitest": "^3.2.4"
  },
  "engines": { "node": ">=22" }
}
```

Copiar `tsconfig.json`, `tsconfig.app.json`, `tsconfig.node.json` de `~/projects/context/cerc/viewer/`. Em `tsconfig.node.json`, `"include"` vira `["vite.config.ts", "src/server/**/*.ts"]`.

`packages/viewer/.nvmrc`: uma linha `24`.

`packages/viewer/vite.config.ts` (Vitest only nesta task):

```ts
/// <reference types="vitest/config" />
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  test: {
    environment: 'node',
    include: ['src/**/*.test.ts'],
  },
})
```

Na raiz `package.json`, ao lado de `workspaces`, adicionar:

```json
"scripts": {
  "viewer": "npm run dev -w akp-viewer"
}
```

```bash
cd ~/projects/akp/packages/viewer
eval "$(fnm env)" && fnm use
# comentar .nvmrc só durante o install se a regra local exigir; descomentar depois
npm install
```

- [ ] **Step 2: Write the failing test**

`packages/viewer/src/server/resolveContextRoot.test.ts`:

```ts
import { mkdirSync, mkdtempSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { describe, expect, it } from 'vitest'
import {
  ContextRootError,
  parseContextArgv,
  resolveContextRoot,
} from './resolveContextRoot'

function tmpDir(): string {
  return mkdtempSync(join(tmpdir(), 'akp-viewer-'))
}

describe('parseContextArgv', () => {
  it('lê --context e --context=', () => {
    expect(parseContextArgv(['node', 'vite', '--context', '/tmp/a'])).toBe('/tmp/a')
    expect(parseContextArgv(['node', 'vite', '--context=/tmp/b'])).toBe('/tmp/b')
    expect(parseContextArgv(['node', 'vite'])).toBeUndefined()
  })
})

describe('resolveContextRoot', () => {
  it('cli vence env e registry', () => {
    const dir = tmpDir()
    expect(
      resolveContextRoot({
        cli: dir,
        env: { AKP_CONTEXT: '/nope' },
        registryPath: '/nope.yml',
      }),
    ).toBe(dir)
  })

  it('env quando não há cli', () => {
    const dir = tmpDir()
    expect(
      resolveContextRoot({
        env: { AKP_CONTEXT: dir },
        registryPath: '/nope.yml',
      }),
    ).toBe(dir)
  })

  it('default_context no registry', () => {
    const a = tmpDir()
    const b = tmpDir()
    const reg = join(tmpDir(), 'config.yml')
    writeFileSync(
      reg,
      `default_context: beta\ncontexts:\n  - name: alpha\n    context_root: ${a}\n  - name: beta\n    context_root: ${b}\n`,
      'utf8',
    )
    expect(resolveContextRoot({ env: {}, registryPath: reg })).toBe(b)
  })

  it('único contexto quando não há default', () => {
    const a = tmpDir()
    const reg = join(tmpDir(), 'config.yml')
    writeFileSync(
      reg,
      `contexts:\n  - name: alpha\n    context_root: ${a}\n`,
      'utf8',
    )
    expect(resolveContextRoot({ env: {}, registryPath: reg })).toBe(a)
  })

  it('ausente levanta ContextRootError', () => {
    expect(() =>
      resolveContextRoot({ env: {}, registryPath: '/tmp/akp-does-not-exist.yml' }),
    ).toThrow(ContextRootError)
  })

  it('YAML ilegível levanta ContextRootError', () => {
    const reg = join(tmpDir(), 'bad.yml')
    writeFileSync(reg, '{{{not yaml', 'utf8')
    expect(() => resolveContextRoot({ env: {}, registryPath: reg })).toThrow(ContextRootError)
  })

  it('path inexistente levanta ContextRootError', () => {
    expect(() =>
      resolveContextRoot({ cli: join(tmpdir(), 'akp-missing-context-dir') }),
    ).toThrow(ContextRootError)
  })
})
```

- [ ] **Step 3: Run test to verify it fails**

```bash
cd ~/projects/akp/packages/viewer
eval "$(fnm env)" && fnm use
npm test
```

Expected: FAIL (módulo inexistente).

- [ ] **Step 4: Write minimal implementation**

`packages/viewer/src/server/resolveContextRoot.ts`:

```ts
import { existsSync, readFileSync, statSync } from 'node:fs'
import { homedir } from 'node:os'
import { resolve } from 'node:path'
import { parse as parseYaml } from 'yaml'

export class ContextRootError extends Error {
  constructor(message: string) {
    super(message)
    this.name = 'ContextRootError'
  }
}

export function parseContextArgv(argv: string[]): string | undefined {
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i]
    if (a === '--context') return argv[i + 1]
    if (a.startsWith('--context=')) return a.slice('--context='.length)
  }
  return undefined
}

export function expandUser(p: string): string {
  if (p === '~') return homedir()
  if (p.startsWith('~/')) return `${homedir()}/${p.slice(2)}`
  return p
}

type Registry = {
  default_context?: string
  contexts?: { name?: string; context_root?: string }[]
}

function loadRegistry(path: string, readFile: (p: string) => string): Registry {
  if (!existsSync(path)) return {}
  try {
    const data = parseYaml(readFile(path))
    return data && typeof data === 'object' ? (data as Registry) : {}
  } catch {
    throw new ContextRootError(`registry YAML ilegível: ${path}`)
  }
}

function mustDir(p: string, existsDir: (path: string) => boolean): string {
  const abs = resolve(expandUser(p))
  if (!existsDir(abs)) {
    throw new ContextRootError(`context_root inexistente: ${abs}`)
  }
  return abs
}

export function resolveContextRoot(opts: {
  cli?: string
  env?: NodeJS.ProcessEnv
  registryPath?: string
  readFile?: (path: string) => string
  existsDir?: (path: string) => boolean
}): string {
  const env = opts.env ?? process.env
  const readFile = opts.readFile ?? ((p) => readFileSync(p, 'utf8'))
  const existsDir =
    opts.existsDir ??
    ((p) => {
      try {
        return statSync(p).isDirectory()
      } catch {
        return false
      }
    })
  const registryPath = opts.registryPath ?? `${homedir()}/.akp/config.yml`

  if (opts.cli) return mustDir(opts.cli, existsDir)
  const fromEnv = env.AKP_CONTEXT
  if (fromEnv) return mustDir(fromEnv, existsDir)

  const data = loadRegistry(registryPath, readFile)
  const contexts = data.contexts ?? []
  let chosen = data.default_context
    ? contexts.find((c) => c.name === data.default_context)
    : undefined
  if (!chosen && contexts.length === 1) chosen = contexts[0]
  if (!chosen?.context_root) {
    throw new ContextRootError(
      'context_root indefinido: passe --context, AKP_CONTEXT, ou ~/.akp/config.yml (akp-init)',
    )
  }
  return mustDir(chosen.context_root, existsDir)
}
```

- [ ] **Step 5: Run test to verify it passes**

```bash
cd ~/projects/akp/packages/viewer
eval "$(fnm env)" && fnm use
npm test
```

Expected: PASS

- [ ] **Step 6: Commit**

```bash
cd ~/projects/akp
git add packages/viewer package.json package-lock.json
git commit -m "$(cat <<'EOF'
feat: pacote akp-viewer com resolução de context_root

Mesma ordem do Python: --context, AKP_CONTEXT, registry.
EOF
)"
```

---

### Task 3: `handleKnowledgeRequest` + plugin Vite

**Files:**
- Create: `packages/viewer/src/server/handleKnowledgeRequest.ts`
- Create: `packages/viewer/src/server/handleKnowledgeRequest.test.ts`
- Create: `packages/viewer/src/server/knowledgePlugin.ts`
- Modify: `packages/viewer/vite.config.ts`

**Interfaces:**
- Consumes: `resolveContextRoot`, `parseContextArgv`
- Produces:
  - `export type KnowledgeResponse = { status: number; body: string; contentType: string }`
  - `export function handleKnowledgeRequest(contextRoot: string, urlPathAndQuery: string): KnowledgeResponse`
  - `export function knowledgePlugin(contextRoot: string): Plugin` — registra em `configureServer` **e** `configurePreviewServer`

- [ ] **Step 1: Write the failing test**

`packages/viewer/src/server/handleKnowledgeRequest.test.ts`:

```ts
import { mkdirSync, mkdtempSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { describe, expect, it } from 'vitest'
import { handleKnowledgeRequest } from './handleKnowledgeRequest'

function ctx(): string {
  const root = mkdtempSync(join(tmpdir(), 'akp-know-'))
  mkdirSync(join(root, 'graph'))
  mkdirSync(join(root, 'docs', 'architecture'), { recursive: true })
  writeFileSync(join(root, 'graph', 'nodes.json'), '[]', 'utf8')
  writeFileSync(join(root, 'graph', 'edges.json'), '[]', 'utf8')
  writeFileSync(join(root, 'graph', 'metadata.json'), '{}', 'utf8')
  writeFileSync(join(root, 'docs', 'architecture', 'a.md'), '# hi\n', 'utf8')
  writeFileSync(join(root, 'secret.txt'), 'nope', 'utf8')
  return root
}

describe('handleKnowledgeRequest', () => {
  it('serve os três JSON do grafo', () => {
    const root = ctx()
    for (const name of ['nodes.json', 'edges.json', 'metadata.json']) {
      const r = handleKnowledgeRequest(root, `/graph/${name}`)
      expect(r.status).toBe(200)
      expect(r.contentType).toMatch(/json/)
    }
  })

  it('serve markdown via source', () => {
    const root = ctx()
    const r = handleKnowledgeRequest(
      root,
      '/doc?source=docs/architecture/a.md',
    )
    expect(r.status).toBe(200)
    expect(r.body).toContain('# hi')
    expect(r.contentType).toMatch(/markdown|text/)
  })

  it('400 em path traversal', () => {
    const root = ctx()
    const r = handleKnowledgeRequest(root, '/doc?source=../secret.txt')
    expect(r.status).toBe(400)
  })

  it('404 fora de graph json canônico e docs/**/*.md', () => {
    const root = ctx()
    expect(handleKnowledgeRequest(root, '/graph/search-index.json').status).toBe(404)
    expect(handleKnowledgeRequest(root, '/doc?source=secret.txt').status).toBe(404)
    expect(handleKnowledgeRequest(root, '/graph/missing.json').status).toBe(404)
  })
})
```

- [ ] **Step 2: Run test to verify it fails**

```bash
cd ~/projects/akp/packages/viewer && eval "$(fnm env)" && fnm use && npm test
```

Expected: FAIL (módulo inexistente).

- [ ] **Step 3: Write minimal implementation**

`packages/viewer/src/server/handleKnowledgeRequest.ts`:

```ts
import { existsSync, readFileSync, realpathSync } from 'node:fs'
import { join, posix, sep } from 'node:path'

export type KnowledgeResponse = {
  status: number
  body: string
  contentType: string
}

const GRAPH_FILES = new Set(['nodes.json', 'edges.json', 'metadata.json'])

function fail(status: number, body: string): KnowledgeResponse {
  return { status, body, contentType: 'text/plain; charset=utf-8' }
}

function inside(rootReal: string, candidate: string): boolean {
  const prefix = rootReal.endsWith(sep) ? rootReal : rootReal + sep
  return candidate === rootReal || candidate.startsWith(prefix)
}

export function handleKnowledgeRequest(
  contextRoot: string,
  urlPathAndQuery: string,
): KnowledgeResponse {
  const rootReal = realpathSync(contextRoot)
  const url = new URL(urlPathAndQuery, 'http://viewer.local')
  const pathname = decodeURIComponent(url.pathname)

  if (pathname.startsWith('/graph/')) {
    const name = pathname.slice('/graph/'.length)
    if (!GRAPH_FILES.has(name) || name.includes('..') || name.includes('/') || name.includes('\\')) {
      return fail(404, 'not found')
    }
    const abs = join(rootReal, 'graph', name)
    if (!existsSync(abs)) return fail(404, 'not found')
    const real = realpathSync(abs)
    if (!inside(rootReal, real)) return fail(400, 'bad path')
    return {
      status: 200,
      body: readFileSync(real, 'utf8'),
      contentType: 'application/json; charset=utf-8',
    }
  }

  if (pathname === '/doc') {
    const source = url.searchParams.get('source') || ''
    const norm = source.replace(/\\/g, '/')
    if (!norm || norm.includes('..') || !norm.startsWith('docs/') || !norm.endsWith('.md')) {
      return fail(norm.includes('..') ? 400 : 404, 'bad source')
    }
    const abs = join(rootReal, ...norm.split('/'))
    if (!existsSync(abs)) return fail(404, 'not found')
    const real = realpathSync(abs)
    if (!inside(rootReal, real)) return fail(400, 'bad path')
    return {
      status: 200,
      body: readFileSync(real, 'utf8'),
      contentType: 'text/markdown; charset=utf-8',
    }
  }

  return fail(404, 'not found')
}
```

`packages/viewer/src/server/knowledgePlugin.ts`:

```ts
import type { Plugin } from 'vite'
import { handleKnowledgeRequest } from './handleKnowledgeRequest'

export function knowledgePlugin(contextRoot: string): Plugin {
  const mount = (
    server: { middlewares: { use: (path: string, fn: (req: any, res: any, next: () => void) => void) => void } },
  ) => {
    server.middlewares.use('/knowledge', (req, res, _next) => {
      const url = req.url || '/'
      const result = handleKnowledgeRequest(contextRoot, url)
      res.statusCode = result.status
      res.setHeader('Content-Type', result.contentType)
      res.end(result.body)
    })
  }
  return {
    name: 'akp-knowledge',
    configureServer: mount,
    configurePreviewServer: mount,
  }
}
```

Substituir `packages/viewer/vite.config.ts` pelo arquivo completo:

```ts
/// <reference types="vitest/config" />
import { readFileSync } from 'node:fs'
import { homedir } from 'node:os'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'
import { knowledgePlugin } from './src/server/knowledgePlugin'
import {
  ContextRootError,
  parseContextArgv,
  resolveContextRoot,
} from './src/server/resolveContextRoot'

const __dirname = path.dirname(fileURLToPath(import.meta.url))
const schemaPath = path.resolve(
  __dirname,
  '../../skills/akp-knowledge/contracts/sdg.schema.json',
)
const schema = JSON.parse(readFileSync(schemaPath, 'utf8')) as {
  $defs?: { rel?: { enum?: string[] } }
}
const EDGE_TYPES = schema.$defs?.rel?.enum
if (!Array.isArray(EDGE_TYPES)) {
  throw new Error(`EDGE_TYPES ausente em ${schemaPath}`)
}

function contextRootOrExit(): string {
  try {
    return resolveContextRoot({
      cli: parseContextArgv(process.argv),
      env: process.env,
      registryPath: `${homedir()}/.akp/config.yml`,
    })
  } catch (err) {
    const msg = err instanceof ContextRootError ? err.message : String(err)
    console.error(msg)
    process.exit(1)
  }
}

export default defineConfig(() => {
  const isTest = process.env.VITEST === 'true'
  const contextRoot = isTest ? __dirname : contextRootOrExit()
  return {
    plugins: isTest ? [react()] : [react(), knowledgePlugin(contextRoot)],
    define: {
      __AKP_EDGE_TYPES__: JSON.stringify(EDGE_TYPES),
    },
    server: {
      port: 5177,
      fs: { allow: isTest ? [__dirname] : [__dirname, contextRoot] },
    },
    preview: { port: 5177 },
    test: {
      environment: 'node',
      include: ['src/**/*.test.ts'],
    },
  }
})
```

`packages/viewer/src/vite-env.d.ts`:

```ts
/// <reference types="vite/client" />

declare const __AKP_EDGE_TYPES__: readonly string[]
```

- [ ] **Step 4: Run test to verify it passes**

```bash
cd ~/projects/akp/packages/viewer && eval "$(fnm env)" && fnm use && npm test
```

Expected: PASS (incluindo os testes da Task 2).

- [ ] **Step 5: Commit**

```bash
cd ~/projects/akp
git add packages/viewer
git commit -m "$(cat <<'EOF'
feat: middleware /knowledge para grafo e markdown do contexto

Leitura só de graph/{nodes,edges,metadata}.json e docs/**/*.md.
EOF
)"
```

---

### Task 4: Extração do canvas + hubs sem allowlist

**Files:**
- Create (cópia): todo `src/` de `~/projects/context/cerc/viewer` **exceto** `src/data/generated/`
- Create: `index.html`, `src/main.tsx`, `src/App.css`, `public/`, componentes, layout
- Modify: `packages/viewer/src/types.ts` (sem import de `generated/enums`)
- Modify: `packages/viewer/src/data/hubs.ts`
- Modify: testes copiados (IDs genéricos — ver script abaixo)
- Delete after copy: `scripts/sync-graph.mjs` se tiver vindo no rsync
- Create: `packages/viewer/src/data/nodeTypes.ts`
- Create: `packages/viewer/src/data/edgeTypes.ts`

**Interfaces:**
- Consumes: `resolveHubIds(nodes)` só attrs; `__AKP_EDGE_TYPES__`
- Produces: app compilável com testes de ego/focus/elk verdes em fixtures genéricas

- [ ] **Step 1: Copiar o app CERC sem generated e sem scripts**

```bash
mkdir -p ~/projects/akp/packages/viewer
rsync -a \
  --exclude node_modules --exclude dist --exclude superpowers \
  --exclude src/data/generated --exclude scripts \
  --exclude package.json --exclude package-lock.json \
  --exclude vite.config.ts --exclude .nvmrc \
  --exclude tsconfig.json --exclude tsconfig.app.json --exclude tsconfig.node.json \
  ~/projects/context/cerc/viewer/ ~/projects/akp/packages/viewer/
```

Não copiar `node_modules` do CERC.

- [ ] **Step 2: Types e enums sem `generated/`**

`packages/viewer/src/data/nodeTypes.ts`:

```ts
export const NODE_TYPES = [
  'service',
  'api',
  'event',
  'topic',
  'subscription',
  'database',
  'domain',
  'concept',
  'participant',
  'external_system',
  'adr',
  'document',
  'activity',
  'layout',
  'library',
  'analysis',
] as const
export type NodeType = (typeof NODE_TYPES)[number]
```

(`analysis` entra porque o `build_graph` emite esse tipo; a one-liner do frontmatter omite.)

`packages/viewer/src/data/edgeTypes.ts`:

```ts
export const EDGE_TYPES = __AKP_EDGE_TYPES__
export type CatalogEdgeType = (typeof EDGE_TYPES)[number]
```

Substituir o topo de `packages/viewer/src/types.ts`:

```ts
import type { CatalogEdgeType } from './data/edgeTypes'
import type { NodeType } from './data/nodeTypes'

export type { NodeType }
export type EdgeType = CatalogEdgeType | 'via'
```

Remover `import type { GeneratedEdgeType, GeneratedNodeType } from './data/generated/enums'`.

No topo de `graph.ts`, **já nesta task** (senão o Vitest explode sem `generated/`):

apagar

```ts
import nodesJson from './generated/nodes.json'
import edgesJson from './generated/edges.json'
import metaJson from './generated/metadata.json'

export const allNodes = nodesJson as GraphNode[]
export const allEdges = edgesJson as GraphEdge[]
export const graphMeta = metaJson as GraphMeta
```

e colocar stubs (Task 6 troca por `loadGraph`):

```ts
export let allNodes: GraphNode[] = []
export let allEdges: GraphEdge[] = []
export let graphMeta: GraphMeta = {
  generated_at: '',
  generator: '',
  counts: { nodes: 0, edges: 0, by_type: {} },
  note: '',
}
```

`packages/viewer/src/data/enums.contract.test.ts` vira:

```ts
import { readFileSync } from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { describe, expect, it } from 'vitest'
import { EDGE_TYPES } from './edgeTypes'
import type { EdgeType } from '../types'

const schemaPath = path.resolve(
  path.dirname(fileURLToPath(import.meta.url)),
  '../../../../skills/akp-knowledge/contracts/sdg.schema.json',
)

describe('EDGE_TYPES vs sdg.schema.json', () => {
  it('espelha $defs.rel.enum', () => {
    const schema = JSON.parse(readFileSync(schemaPath, 'utf8')) as {
      $defs: { rel: { enum: string[] } }
    }
    expect([...EDGE_TYPES].sort()).toEqual([...schema.$defs.rel.enum].sort())
  })

  it('EdgeType aceita valor de catálogo', () => {
    const sample: EdgeType = 'publishes'
    expect(EDGE_TYPES.includes(sample as (typeof EDGE_TYPES)[number])).toBe(true)
  })
})
```

- [ ] **Step 3: Hubs só por attrs + testes âncora**

Substituir `packages/viewer/src/data/hubs.ts` por:

```ts
import type { GraphNode } from '../types'

export function resolveHubIds(nodes: GraphNode[]): Set<string> {
  const set = new Set<string>()
  for (const n of nodes) {
    if (n.attrs?.hub === true || n.attrs?.role === 'egress') {
      set.add(n.id)
    }
  }
  return set
}
```

Criar `packages/viewer/src/data/hubs.test.ts`:

```ts
import { describe, expect, it } from 'vitest'
import { resolveHubIds } from './hubs'
import type { GraphNode } from '../types'

function n(partial: Partial<GraphNode> & Pick<GraphNode, 'id' | 'type' | 'label'>): GraphNode {
  return { domain: null, source: 't.md', tags: [], attrs: {}, ...partial }
}

describe('resolveHubIds', () => {
  it('só hub true ou role egress; tag hub não conta', () => {
    const nodes = [
      n({ id: 'topic:out', type: 'topic', label: 'out', attrs: { hub: true } }),
      n({ id: 'topic:eg', type: 'topic', label: 'eg', attrs: { role: 'egress' } }),
      n({ id: 'topic:other', type: 'topic', label: 'other', attrs: { role: 'ingress' } }),
      n({ id: 'topic:tagged', type: 'topic', label: 'tagged', tags: ['hub'] }),
    ]
    expect([...resolveHubIds(nodes)].sort()).toEqual(['topic:eg', 'topic:out'])
  })
})
```

Em `egoGraph.test.ts`, o `const hubs = new Set([OUT_HUB])` permanece (o teste injeta o set). IDs do arquivo ainda têm nomes de empresa — **Step 4** limpa.

Em `DetailPanel.tsx`: remover `import { DEFAULT_HUB_IDS }` e o default `hubIds = new Set(DEFAULT_HUB_IDS)`. Default: `hubIds = new Set<string>()`.

Em `App.tsx` o `useMemo(() => resolveHubIds(allNodes), [])` já está certo depois da extração (ainda usa `allNodes` importado — Task 6 muda o boot).

- [ ] **Step 4: Sanitizar strings de empresa nos testes e no src copiado**

Rodar **exato**:

```bash
cd ~/projects/akp/packages/viewer
python3 - <<'PY'
from pathlib import Path
root = Path('.')
repls = [
    ('db:bk-depositaria-database', 'db:book-ledger'),
    ('db:tio-depositaria-database', 'db:queue-ledger'),
    ('api:depositaria-http-proxy', 'api:http-proxy'),
    ('svc:publica-gestops-depositaria-front', 'svc:portal-front'),
    ('topic:depositaria.', 'topic:'),
    ('layout:CERC-TB001', 'layout:TB001'),
    ('id: layout:CERC-TB001', 'id: layout:TB001'),
]
skip = {'node_modules', 'dist', '.git'}
for p in root.rglob('*'):
    if any(part in skip for part in p.parts):
        continue
    if p.suffix not in {'.ts', '.tsx', '.css', '.html', '.md', '.json'} or not p.is_file():
        continue
    if p.name in {'package-lock.json'}:
        continue
    text = p.read_text(encoding='utf-8')
    orig = text
    for a, b in repls:
        text = text.replace(a, b)
    if text != orig:
        p.write_text(text, encoding='utf-8')
        print('updated', p)
PY
```

Isto **não** remove `cerc2-` nem `PLATFORM_TO_GCP` — Task 5. `index.html` title `CERC Knowledge Viewer` → `AKP Knowledge Viewer` nesta task:

```html
<title>AKP Knowledge Viewer</title>
```

- [ ] **Step 5: Caso âncora com `attrs.hub` (além do set injetado)**

No `egoGraph.test.ts`, depois do teste âncora existente, adicionar (IDs já sanitizados: `OUT_HUB` deve ser `topic:async-output.topic`):

```ts
  it('resolveHubIds do grafo corta o fan-out igual ao set injetado', () => {
    const withAttr = nodes.map((x) =>
      x.id === OUT_HUB ? { ...x, attrs: { ...x.attrs, hub: true } } : x,
    )
    const hubIds = resolveHubIds(withAttr)
    const g = buildEgoGraph(ASYNC, withAttr, edges, { hubIds, includeRuntime: true })
    const ids = new Set(g.nodes.map((x) => x.id))
    expect(ids.has(OUT_HUB)).toBe(true)
    expect(ids.has(OTHER_CONSUMER)).toBe(false)
    expect(g.hubsCut).toContain(OUT_HUB)
  })
```

Importar `resolveHubIds` no arquivo de teste.

- [ ] **Step 6: Run tests — ego/focus/elk devem passar; gcp ainda usa cerc2 e pode passar até a Task 5**

```bash
cd ~/projects/akp/packages/viewer
eval "$(fnm env)" && fnm use
npm test
```

Expected: PASS nos testes de ego, hubs, focus filters, elk, enums, resolveContextRoot, handleKnowledgeRequest. Se `graph.gcp.test.ts` ainda passa com `cerc2-`, ok nesta task.

- [ ] **Step 7: Commit**

```bash
cd ~/projects/akp
git add packages/viewer
git commit -m "$(cat <<'EOF'
feat: extrair canvas CERC para packages/viewer

Hubs só por attrs; types sem generated/; fixtures sem depositaria.
EOF
)"
```

---

### Task 5: Famílias de cloud e agrupamento genéricos

**Files:**
- Modify: `packages/viewer/src/data/graph.ts` (remover `GCP_SCOPE_ORDER`, `GCP_SCOPE_LABELS`, `PLATFORM_TO_GCP`, `gcpFamilyFromInfraPath`, regex `cerc2-`)
- Modify: `packages/viewer/src/data/graph.gcp.test.ts` (reescrito)
- Modify: `packages/viewer/src/layout/elkLayout.ts` (`PLATFORM_META`)
- Modify: `packages/viewer/src/data/projectHiddenTopics.ts` (`shortTopicLabel`)

**Interfaces:**
- Consumes: `attrs.gcp_project_pattern`, `attrs.deploy_project`, `attrs.deploy_platform`
- Produces:
  - `normalizeCloudProject(raw: string): string | null` — `{env}` e envs viram `*`; sem prefixo de empresa
  - `cloudFamilyOf(node)` — alias exportado também como `gcpFamilyOf` **somente se** algum caller interno ainda usar o nome; preferir `cloudFamilyOf`. Callers (`listGcpScopes`, `subgraphForGcpScope`, Toolbar) podem manter os nomes de função públicos atuais para não reescrever Toolbar, mas a **implementação** não mapeia `bk`→família chumbada: sem pattern/project → `unscoped` para tipos deployáveis
  - `gcpScopeLabel(scope)` retorna o próprio `scope` (chip = dado)

Regra de normalização (genérica):

1. trim + lower
2. substituir `{env}` por `*`
3. substituir segmento de ambiente `stg|int|prd|dev|hml` + dígitos opcionais no **último** hífen-grupo por `*`
4. se já termina com `-*`, manter a família (`p-tio-*` de `p-tio-{env}-01`)

Não usar `infra_path` para inferir família (isso era mapa CERC `/bk/` → `cerc2-book-*`).

- [ ] **Step 1: Write the failing test**

Substituir `graph.gcp.test.ts` inteiro por:

```ts
import { describe, expect, it } from 'vitest'
import {
  gcpFamilyOf,
  listGcpScopes,
  normalizeGcpProject,
  subgraphForGcpScope,
} from './graph'
import type { GraphEdge, GraphNode } from '../types'

function n(
  partial: Partial<GraphNode> & Pick<GraphNode, 'id' | 'type' | 'label'>,
): GraphNode {
  return { domain: null, source: 'test.md', tags: [], attrs: {}, ...partial }
}

function e(id: string, from: string, to: string, type: GraphEdge['type']): GraphEdge {
  return { id, from, to, type, source: 'test.md', confidence: 'validated' }
}

describe('normalizeGcpProject', () => {
  it('normaliza {env} e stg para *', () => {
    expect(normalizeGcpProject('p-tio-{env}-01')).toBe('p-tio-*')
    expect(normalizeGcpProject('p-book-stg-01')).toBe('p-book-*')
    expect(normalizeGcpProject('p-tio-*')).toBe('p-tio-*')
  })
})

describe('gcpFamilyOf', () => {
  it('prioridade: gcp_project_pattern > deploy_project; platform sozinha não inventa família', () => {
    expect(
      gcpFamilyOf(
        n({
          id: 'svc:x',
          type: 'service',
          label: 'x',
          attrs: {
            gcp_project_pattern: 'p-book-{env}-01',
            deploy_project: 'p-tio-stg-01',
            deploy_platform: 'tio',
          },
        }),
      ),
    ).toBe('p-book-*')
    expect(
      gcpFamilyOf(
        n({
          id: 'svc:y',
          type: 'service',
          label: 'y',
          attrs: { deploy_project: 'p-tio-stg-01' },
        }),
      ),
    ).toBe('p-tio-*')
    expect(
      gcpFamilyOf(
        n({
          id: 'svc:z',
          type: 'service',
          label: 'z',
          attrs: { deploy_platform: 'bk' },
        }),
      ),
    ).toBe('unscoped')
  })

  it('concept não é cloud; layout sem pattern é unscoped', () => {
    expect(gcpFamilyOf(n({ id: 'layout:TB001', type: 'layout', label: 'TB001' }))).toBe(
      'unscoped',
    )
    expect(gcpFamilyOf(n({ id: 'concept:X', type: 'concept', label: 'X' }))).toBeNull()
  })
})

describe('listGcpScopes / subgraphForGcpScope', () => {
  const svcTio = n({
    id: 'svc:sync',
    type: 'service',
    label: 'sync',
    attrs: { deploy_project: 'p-tio-stg-01' },
  })
  const svcBook = n({
    id: 'svc:async',
    type: 'service',
    label: 'async',
    attrs: { gcp_project_pattern: 'p-book-{env}-01' },
  })
  const topic = n({
    id: 'topic:orders',
    type: 'topic',
    label: 'orders',
    attrs: { gcp_project_pattern: 'p-tio-{env}-01' },
  })
  const layout = n({ id: 'layout:TB001', type: 'layout', label: 'TB001' })
  const nodes = [svcTio, svcBook, topic, layout]
  const edges: GraphEdge[] = [
    e('c1', 'svc:sync', 'topic:orders', 'consumes'),
    e('ref', 'topic:orders', 'layout:TB001', 'references'),
  ]

  it('lista famílias presentes; concept não gera unscoped extra', () => {
    expect(listGcpScopes([...nodes, n({ id: 'concept:X', type: 'concept', label: 'X' })])).toEqual(
      ['p-book-*', 'p-tio-*', 'unscoped'],
    )
  })

  it('filtro p-tio-* inclui sync + topic; hops puxam layout; não inclui async', () => {
    const g = subgraphForGcpScope('p-tio-*', nodes, edges)
    const ids = new Set(g.nodes.map((x) => x.id))
    expect(ids.has('svc:sync')).toBe(true)
    expect(ids.has('topic:orders')).toBe(true)
    expect(ids.has('layout:TB001')).toBe(true)
    expect(ids.has('svc:async')).toBe(false)
  })
})
```

`listGcpScopes` deve ordenar lexicograficamente as famílias (sem ordem canônica de empresa), com `unscoped` por último se presente.

- [ ] **Step 2: Run test to verify it fails**

```bash
cd ~/projects/akp/packages/viewer && eval "$(fnm env)" && fnm use && npm test -- src/data/graph.gcp.test.ts
```

Expected: FAIL (implementação ainda `cerc2-` / mapa `bk`).

- [ ] **Step 3: Write minimal implementation**

Em `graph.ts`, apagar `GCP_SCOPE_ORDER`, `GCP_SCOPE_LABELS`, `PLATFORM_TO_GCP`, `gcpFamilyFromInfraPath`. Substituir:

```ts
export function normalizeGcpProject(raw: string): string | null {
  const s = raw.trim().toLowerCase()
  if (!s) return null
  const withEnv = s.replace(/\{env\}/g, '*')
  const envSeg = withEnv.replace(
    /-(stg|int|prd|dev|hml)-?\d*$/i,
    '-*',
  )
  if (envSeg.endsWith('-*')) return envSeg
  const m = envSeg.match(/^(.*)-(\d+)$/)
  if (m) return `${m[1]}-*`
  return envSeg
}

export function gcpFamilyOf(node: GraphNode): string | null {
  if (!GCP_NODE_TYPES.has(node.type)) return null
  const pattern = node.attrs?.gcp_project_pattern
  if (typeof pattern === 'string') {
    const fam = normalizeGcpProject(pattern)
    if (fam) return fam
  }
  const project = node.attrs?.deploy_project
  if (typeof project === 'string') {
    const fam = normalizeGcpProject(project)
    if (fam) return fam
  }
  return 'unscoped'
}

export function listGcpScopes(nodes: GraphNode[]): string[] {
  const present = new Set<string>()
  for (const n of nodes) {
    const fam = gcpFamilyOf(n)
    if (fam) present.add(fam)
  }
  const rest = [...present].filter((k) => k !== 'unscoped').sort()
  if (present.has('unscoped')) rest.push('unscoped')
  return rest
}

export function gcpScopeLabel(scope: string): string {
  return scope === '*' ? 'Todos os projetos' : scope
}
```

Manter `GCP_NODE_TYPES` e `subgraphForGcpScope` (já filtram por `gcpFamilyOf`).

Em `elkLayout.ts`, apagar `PLATFORM_META` chumbado. Onde lia `PLATFORM_META[platform]`, usar:

```ts
function platformMeta(platform: string): { label: string; subtitle: string } {
  return { label: platform, subtitle: `deploy_platform: ${platform}` }
}
```

Em `shortTopicLabel`, ficar só:

```ts
export function shortTopicLabel(topicId: string, node?: GraphNode | null): string {
  const raw = (node?.label || topicId.replace(/^topic:/, '')).trim()
  const cleaned = raw.replace(/\.topic$/i, '')
  const parts = cleaned.split('.').filter(Boolean)
  const short = parts.length > 2 ? parts.slice(-2).join('.') : cleaned
  return short.length > 36 ? `${short.slice(0, 33)}…` : short
}
```

- [ ] **Step 4: Run tests**

```bash
cd ~/projects/akp/packages/viewer && eval "$(fnm env)" && fnm use && npm test
```

Expected: PASS. Confirmar:

```bash
rg -i 'cerc|depositaria|cerc2-' src scripts index.html vite.config.ts || true
```

Expected: sem matches. Se `elkLayout` ou comentários ainda tiverem, apagar nesta task.

- [ ] **Step 5: Commit**

```bash
cd ~/projects/akp
git add packages/viewer
git commit -m "$(cat <<'EOF'
feat: famílias de cloud derivadas dos attrs do grafo

Remove mapa cerc2/bk/tio do viewer; chip mostra o pattern do corpus.
EOF
)"
```

---

### Task 6: Fetch do grafo/markdown + tela de erro + copy do painel

**Files:**
- Modify: `packages/viewer/src/data/graph.ts` (boot)
- Modify: `packages/viewer/src/data/markdown.ts`
- Modify: `packages/viewer/src/App.tsx`
- Modify: `packages/viewer/src/App.css`
- Modify: `packages/viewer/src/components/DetailPanel.tsx`

**Interfaces:**
- Consumes: `GET /knowledge/graph/{nodes,edges,metadata}.json`, `GET /knowledge/doc?source=`
- Produces:
  - `export let allNodes`, `allEdges`, `graphMeta` preenchidos por `loadGraph()`
  - `export async function loadGraph(): Promise<void>` — throw `'GRAPH_UNAVAILABLE'` se qualquer fetch não for 2xx
  - `loadMarkdown(source)` → `fetch('/knowledge/doc?source=' + encodeURIComponent(source))`

- [ ] **Step 1: Write the failing test (markdown fetch + loadGraph mock)**

`packages/viewer/src/data/markdown.test.ts`:

Não dá para mockar `fetch` global com glob antigo. Testar a URL montada extraindo função:

```ts
export function markdownUrl(source: string): string {
  const want = source.replace(/\\/g, '/').replace(/^\.\//, '')
  return `/knowledge/doc?source=${encodeURIComponent(want)}`
}
```

```ts
import { describe, expect, it } from 'vitest'
import { markdownUrl } from './markdown'

describe('markdownUrl', () => {
  it('encodeia source relativo', () => {
    expect(markdownUrl('docs/architecture/services/foo.md')).toBe(
      '/knowledge/doc?source=docs%2Farchitecture%2Fservices%2Ffoo.md',
    )
  })
})
```

- [ ] **Step 2: Run test to verify it fails**

```bash
cd ~/projects/akp/packages/viewer && eval "$(fnm env)" && fnm use && npm test -- src/data/markdown.test.ts
```

Expected: FAIL.

- [ ] **Step 3: Implement markdown + loadGraph**

Substituir `markdown.ts`:

```ts
export function markdownUrl(source: string): string {
  const want = source.replace(/\\/g, '/').replace(/^\.\//, '')
  return `/knowledge/doc?source=${encodeURIComponent(want)}`
}

export async function loadMarkdown(source: string): Promise<string | null> {
  try {
    const res = await fetch(markdownUrl(source))
    if (!res.ok) return null
    return await res.text()
  } catch {
    return null
  }
}
```

No topo de `graph.ts` os stubs da Task 4 (`export let allNodes = []` …) permanecem. Só acrescentar:

```ts
export async function loadGraph(): Promise<void> {
  const files = ['nodes', 'edges', 'metadata'] as const
  const responses = await Promise.all(
    files.map((name) => fetch(`/knowledge/graph/${name}.json`)),
  )
  if (responses.some((r) => !r.ok)) {
    throw new Error('GRAPH_UNAVAILABLE')
  }
  const [nodes, edges, meta] = await Promise.all(responses.map((r) => r.json()))
  allNodes = nodes as GraphNode[]
  allEdges = edges as GraphEdge[]
  graphMeta = meta as GraphMeta
}
```

`App.tsx`: envolver o componente atual (renomear o default atual para `ViewerApp`) e exportar:

```tsx
export default function App() {
  const [ready, setReady] = useState(false)
  const [error, setError] = useState<string | null>(null)
  useEffect(() => {
    loadGraph()
      .then(() => setReady(true))
      .catch(() =>
        setError(
          'Grafo indisponível. Rode build_graph.py --context <root> e recarregue.',
        ),
      )
  }, [])
  if (error) return <div className="graph-unavailable">{error}</div>
  if (!ready) return <div className="graph-unavailable">Carregando grafo…</div>
  return <ViewerApp />
}
```

Importar `loadGraph` de `./data/graph`. `ViewerApp` continua usando `allNodes` / `allEdges` / `graphMeta` depois do ready.

CSS:

```css
.graph-unavailable {
  padding: 2rem;
  font-family: "IBM Plex Sans", sans-serif;
}
```

No `DetailPanel.tsx`, trocar as duas strings:

- `Sem próximo passo — fim do fluxo ou falta \`related:\` no markdown.` → `Sem próximo passo — fim do fluxo.`
- `Sem edges neste grafo — enriquecer \`related:\` no markdown.` → `Sem edges neste grafo — enriquecer edges.yaml.`

- [ ] **Step 4: Run tests**

```bash
cd ~/projects/akp/packages/viewer && eval "$(fnm env)" && fnm use && npm test
```

Expected: PASS. `graph.ts` deixa de importar `generated`.

- [ ] **Step 5: Commit**

```bash
cd ~/projects/akp
git add packages/viewer
git commit -m "$(cat <<'EOF'
feat: viewer busca grafo e markdown via /knowledge

Tela de grafo ausente; painel não manda related: no frontmatter.
EOF
)"
```

---

### Task 7: Docs do engine + portão `rg` no verify

**Files:**
- Modify: `README.md` (raiz AKP) — layout + comando viewer
- Modify: `skills/akp-knowledge/SKILL.md` — uma linha após rebuild
- Modify: `scripts/verify.sh`
- Create: `packages/viewer/README.md`

**Interfaces:**
- Consumes: `packages/viewer` já testável
- Produces: `verify.sh --context …` falha se `rg` achar empresa em `packages/viewer`

- [ ] **Step 1: README do pacote**

`packages/viewer/README.md`:

```markdown
# AKP Knowledge Viewer

Canvas read-only (React Flow + Elk). Um contexto por processo.

## Uso

```bash
cd ~/projects/akp
eval "$(fnm env)" && fnm use --install-if-missing 24
# a partir da raiz, workspace:
npm run viewer -- --context ~/projects/context/cerc
# ou:
export AKP_CONTEXT=~/projects/context/cerc
npm run viewer
```

Abre http://localhost:5177

Grafo precisa existir: `python3 skills/akp-knowledge/scripts/build_graph.py --context <root>`.
```

- [ ] **Step 2: README raiz + skill**

No bloco Layout do `README.md` da raiz, incluir `packages/viewer/`. Depois de Verificação, seção:

```markdown
## Viewer

```bash
eval "$(fnm env)" && fnm use
npm run viewer -- --context ~/projects/context/<nome>
```
```

Em `akp-knowledge/SKILL.md`, no bloco “Após mudança estrutural”, acrescentar:

```markdown
Canvas: `npm run viewer -- --context <root>` na raiz do engine (não é skill).
```

- [ ] **Step 3: verify.sh**

No `scripts/verify.sh`, **depois** de `SCRIPT_DIR=...` e **antes** dos goldens (o `rg` não usa o corpus), inserir:

```bash
VIEWER_DIR="$(cd "$SCRIPT_DIR/../packages/viewer" && pwd)"
if [[ -d "$VIEWER_DIR" ]]; then
  if command -v rg >/dev/null 2>&1; then
    hits="$(rg -i 'cerc|depositaria|cerc2-' \
      --glob '!node_modules/**' --glob '!dist/**' --glob '!package-lock.json' \
      "$VIEWER_DIR/src" "$VIEWER_DIR/index.html" "$VIEWER_DIR/vite.config.ts" \
      "$VIEWER_DIR/scripts" 2>/dev/null || true)"
    if [[ -n "$hits" ]]; then
      fail "viewer-no-company"
      echo "$hits" >&2
    else
      pass "viewer-no-company"
    fi
  else
    fail "viewer-no-company (rg ausente)"
  fi
fi
```

`scripts/` do viewer pode não existir — o glob do `rg` em dir ausente não deve falhar: usar `|| true` no `rg` e só `fail` se hits não-vazios. Se `scripts/` não existe, passar só `src`, `index.html`, `vite.config.ts`.

Ajuste: não passar `$VIEWER_DIR/scripts` se o diretório não existir.

O `fail` incrementa `failed` — o script hoje só declara `failed=0` depois. **Mover** `failed=0` para imediatamente após `CONTEXT="$(cd …)"` se o `rg` ficar antes; ou colocar o bloco `rg` **depois** de `failed=0` (linha atual ~73). Colocar **depois** de `failed=0`.

- [ ] **Step 4: Rodar verify do rg isolado**

```bash
cd ~/projects/akp
rg -i 'cerc|depositaria|cerc2-' \
  --glob '!node_modules/**' --glob '!dist/**' --glob '!package-lock.json' \
  packages/viewer/src packages/viewer/index.html packages/viewer/vite.config.ts
echo exit:$?
```

Expected: exit 1 do `rg` (sem matches) — em ripgrep, no match = exit 1. O `verify.sh` trata hits vazios como PASS.

```bash
cd ~/projects/akp/packages/viewer && eval "$(fnm env)" && fnm use && npm test
```

Expected: PASS

- [ ] **Step 5: Commit**

```bash
cd ~/projects/akp
git add README.md skills/akp-knowledge/SKILL.md scripts/verify.sh packages/viewer/README.md
git commit -m "$(cat <<'EOF'
docs: comando do viewer e portão rg no verify

Engine documenta npm run viewer; CI recusa nome de empresa no pacote.
EOF
)"
```

---

### Task 8: Corpus CERC — `hub: true` + rebuild

**Files:**
- Modify: `~/projects/context/cerc/docs/architecture/topics/depositaria.async-output.topic.md`
- Modify: `~/projects/context/cerc/graph/*` (saída do `build_graph.py`)

**Interfaces:**
- Consumes: Task 1 (`ATTR_PROMOTE`) já no engine
- Produces: `graph/nodes.json` do tópico com `attrs.hub === true`

- [ ] **Step 1: Frontmatter**

No YAML da ficha, ao lado de `tags: [pubsub, tio, async-output, hub]`, adicionar a linha:

```yaml
hub: true
```

Não usar a tag como sinal.

- [ ] **Step 2: Rebuild**

```bash
python3 ~/projects/akp/skills/akp-knowledge/scripts/build_graph.py \
  --context ~/projects/context/cerc
python3 - <<'PY'
import json
from pathlib import Path
nodes = json.loads(Path.home().joinpath('projects/context/cerc/graph/nodes.json').read_text())
n = next(x for x in nodes if x['id'] == 'topic:depositaria.async-output.topic')
assert n['attrs'].get('hub') is True, n.get('attrs')
print('hub ok')
PY
```

Expected: `hub ok`

- [ ] **Step 3: Aceite humano (não CI)**

```bash
cd ~/projects/akp
eval "$(fnm env)" && fnm use
npm run viewer -- --context ~/projects/context/cerc
```

Abrir http://localhost:5177. Focus em `svc:settlement-event-async`: async-output aparece como HUB; consumidores TIO do hub **não** entram no canvas. Segundo: `npm run viewer -- --context ~/projects/context/akp-cerc` sobe sem crash.

Se o Focus âncora falhar, **não** seguir para a Task 9.

- [ ] **Step 4: Commit no repo CERC**

```bash
cd ~/projects/context/cerc
git add docs/architecture/topics/depositaria.async-output.topic.md graph
git commit -m "$(cat <<'EOF'
feat: marcar async-output como hub no grafo

O viewer AKP corta fan-out só com attrs.hub; a tag não basta.
EOF
)"
```

---

### Task 9: Apagar `context/cerc/viewer` e apontar docs

**Files:**
- Delete: `~/projects/context/cerc/viewer/` (árvore inteira versionada; `node_modules` não vai no git)
- Modify: `docs/README.md` (linha Viewer)
- Modify: `graph/README.md` (comando de abrir canvas)
- Modify: `.akp/playbooks/flow-mapping.md` (tirar `viewer npm run sync-graph`)
- Modify: `docs/architecture/{layouts,apis,databases}/_index.md` (pipeline sem `cd viewer`)
- Modify: `docs/architecture/decisions/ADR-002-sdg-edges-catalog.md`, `ADR-004-rag-headroom-retrieval.md`, `2026-07-28-architecture-knowledge-platform-design.md` — pipeline vira `build_graph.py --context` + `npm run viewer` no engine
- Modify: `docs/superpowers/specs/2026-08-26-akp-plataforma-multi-contexto-design.md` §11 — uma frase: implementado em `~/projects/akp/docs/superpowers/specs/2026-08-26-akp-viewer-design.md`. Não reintroduzir seletor multi-contexto.

Não reescrever planos históricos `docs/superpowers/plans/2026-07-29-*` além do necessário: se mencionam `cd viewer`, acrescentar nota no topo “superseded: viewer mora no engine AKP” **ou** deixar o plano histórico intacto (é artefato). Preferir **não** reescrever planos velhos; só docs vivos (README, ADR, playbook, _index, spec plataforma §11).

**Interfaces:**
- Consumes: aceite humano da Task 8
- Produces: `test ! -d ~/projects/context/cerc/viewer`

- [ ] **Step 1: Apagar o app antigo**

```bash
cd ~/projects/context/cerc
git rm -r viewer
```

Se `git rm` reclamar de untracked `node_modules`, `rm -rf viewer` depois de `git rm -r --cached` nos tracked. O treeish versionado some.

- [ ] **Step 2: Docs vivos**

`docs/README.md` linha Viewer:

```
| Viewer | `~/projects/akp/packages/viewer` | `npm run viewer -- --context ~/projects/context/cerc` |
```

`graph/README.md` depois do `build_graph.py`:

```bash
# canvas (engine)
cd ~/projects/akp && npm run viewer -- --context ~/projects/context/cerc
```

`.akp/playbooks/flow-mapping.md` passo 5: só `build_graph.py --context {context_root}`. Sem `sync-graph`.

Em cada `_index.md` citado: remover `cd viewer && npm run sync-graph`; deixar validate + `build_graph.py` com `--context` apontando ao engine.

§11 da plataforma: substituir o parágrafo do refactor runtime multi-contexto por:

```
Fase 4 entregue em ~/projects/akp/docs/superpowers/specs/2026-08-26-akp-viewer-design.md
(packages/viewer, um contexto por processo, middleware /knowledge). Seletor multi-contexto fora.
```

- [ ] **Step 3: Conferir**

```bash
test ! -d ~/projects/context/cerc/viewer && echo gone
rg -n 'npm run sync-graph' ~/projects/context/cerc/docs ~/projects/context/cerc/.akp/playbooks || true
```

Expected: `gone`. Hits de `sync-graph` só em planos históricos (ok) ou zero em docs vivos.

- [ ] **Step 4: Commit no repo CERC**

```bash
cd ~/projects/context/cerc
git add -A
git commit -m "$(cat <<'EOF'
chore: mover o knowledge viewer para o engine AKP

Canvas deixa o repo de contexto; abrir via npm run viewer no akp.
EOF
)"
```

---

## Self-review (cobertura da spec)

| Spec | Task |
|---|---|
| `packages/viewer`, nome `akp-viewer` | 2 |
| Um contexto por processo / ordem cli-env-registry | 2, 3 |
| Middleware `/knowledge`, sem generated, preview + dev | 3, 6 |
| Vite não exit 1 no Vitest | 3 |
| `hub`/`role` no frontmatter + ATTR_PROMOTE | 1, 8 |
| Sem allowlist; tag não conta | 4 |
| Famílias de cloud derivadas; sem cerc2 no src | 5 |
| Sub Flows por `deploy_platform` genérico | 5 (`platformMeta`) |
| `shortTopicLabel` sem prefixo de empresa | 5 |
| Copy sem `related:` | 6 |
| Tela grafo indisponível | 6 |
| `npm run viewer`, README, skill uma linha | 7 |
| `verify.sh` rg | 7 |
| Aceite humano CERC + akp-cerc | 8 |
| Apagar `context/cerc/viewer` depois | 9 |
| Sem skill, sem CLI, sem dist hospedado, sem Playwright | (não-objetivos — nenhuma task) |
| EDGE_TYPES do schema | 3 (`define`) + 4 (teste contrato) |
| NODE_TYPES const + analysis | 4 |
)