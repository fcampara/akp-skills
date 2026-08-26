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
