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
