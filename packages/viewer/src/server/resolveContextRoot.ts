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
