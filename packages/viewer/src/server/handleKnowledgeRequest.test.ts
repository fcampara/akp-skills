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
