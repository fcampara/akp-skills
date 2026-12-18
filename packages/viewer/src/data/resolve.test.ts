import { describe, expect, it } from 'vitest'
import type { GraphEdge, GraphNode } from '../types'
import { docPathForId, documentedBy, findNode, nodeForDoc, type Resolver } from './resolve'

const node = (id: string, source: string, type = 'service'): GraphNode =>
  ({ id, type, label: id, domain: null, source, tags: [], attrs: {} }) as GraphNode

const nodes = [
  node('svc:a', 'docs/services/a.md'),
  node('analysis:a', 'docs/graph/edges.yaml', 'analysis'),
  node('domain:x', ''),
]
const r: Resolver = {
  nodesById: new Map(nodes.map((n) => [n.id, n])),
  pathById: null,
  lint: { docs: { 'docs/analyses/a.md': { kind: 'analysis', codes: [] } } },
}

describe('resolve', () => {
  it('acha o nó com e sem prefixo', () => {
    expect(findNode('svc:a', nodes, r.nodesById)?.id).toBe('svc:a')
    expect(findNode('a', nodes, r.nodesById)?.id).toBe('svc:a')
    expect(findNode('lib:a', nodes, r.nodesById)).toBeNull()
  })

  it('caminho pelo source, pelo índice e pelo lint', () => {
    expect(docPathForId('svc:a', r)).toBe('docs/services/a.md')
    expect(docPathForId('analysis:a', r)).toBe('docs/analyses/a.md')
    expect(docPathForId('guide:g', { ...r, pathById: new Map([['guide:g', 'docs/guides/g.md']]) })).toBe('docs/guides/g.md')
    expect(docPathForId('domain:x', r)).toBeNull()
  })

  it('quem documenta e o nó de um documento', () => {
    const edges = [{ id: 'e', from: 'analysis:a', to: 'svc:a', type: 'documents' }] as GraphEdge[]
    expect(documentedBy('svc:a', edges)).toEqual(['analysis:a'])
    expect(nodeForDoc('docs\\services\\a.md', null, r, nodes)?.id).toBe('svc:a')
    expect(nodeForDoc('docs/analyses/a.md', 'analysis:a', r, nodes)?.id).toBe('analysis:a')
  })
})
