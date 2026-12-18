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
  writeFileSync(join(root, 'graph', 'search-index.json'), '{"chunks":[]}', 'utf8')
  writeFileSync(join(root, 'graph', 'lint.json'), '{"docs":{}}', 'utf8')
  writeFileSync(join(root, 'graph', 'other.json'), '{}', 'utf8')
  writeFileSync(join(root, 'docs', 'architecture', 'a.md'), '# hi\n', 'utf8')
  writeFileSync(join(root, 'secret.txt'), 'nope', 'utf8')
  return root
}

describe('handleKnowledgeRequest', () => {
  it('serve os JSON do grafo, o índice de busca e o lint', () => {
    const root = ctx()
    for (const name of ['nodes.json', 'edges.json', 'metadata.json', 'search-index.json', 'lint.json']) {
      const r = handleKnowledgeRequest(root, `/graph/${name}`)
      expect(r.status).toBe(200)
      expect(r.contentType).toMatch(/json/)
    }
  })

  it('serve o view.json (visão por camadas) e 404 quando ainda não foi gerado', () => {
    const root = ctx()
    expect(handleKnowledgeRequest(root, '/graph/view.json').status).toBe(404)
    writeFileSync(join(root, 'graph', 'view.json'), '{"schema_version":1,"nodes":[],"edges":[]}', 'utf8')
    const r = handleKnowledgeRequest(root, '/graph/view.json')
    expect(r.status).toBe(200)
    expect(r.contentType).toMatch(/json/)
    expect(JSON.parse(r.body).schema_version).toBe(1)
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
    expect(handleKnowledgeRequest(root, '/doc?source=docs/../secret.md').status).toBe(400)
  })

  it('404 fora de graph json canônico e docs/**/*.md', () => {
    const root = ctx()
    expect(handleKnowledgeRequest(root, '/graph/other.json').status).toBe(404)
    expect(handleKnowledgeRequest(root, '/graph/../secret.txt').status).toBe(404)
    expect(handleKnowledgeRequest(root, '/graph/..%2fsecret.txt').status).toBe(404)
    expect(handleKnowledgeRequest(root, '/doc?source=secret.txt').status).toBe(404)
    expect(handleKnowledgeRequest(root, '/graph/missing.json').status).toBe(404)
  })
})
