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
  return {
    domain: null,
    source: 'test.md',
    tags: [],
    attrs: {},
    ...partial,
  }
}

function e(id: string, from: string, to: string, type: GraphEdge['type']): GraphEdge {
  return { id, from, to, type, source: 'test.md', confidence: 'validated' }
}

describe('normalizeGcpProject / gcpFamilyOf', () => {
  it('normaliza pattern e deploy_project STG', () => {
    expect(normalizeGcpProject('cerc2-tio-{env}-01')).toBe('cerc2-tio-*')
    expect(normalizeGcpProject('cerc2-book-stg-01')).toBe('cerc2-book-*')
    expect(normalizeGcpProject('cerc2-tioplatform-stg-01')).toBe('cerc2-tioplatform-*')
    expect(normalizeGcpProject('cerc2-receivables-stg-01')).toBe('cerc2-receivables-*')
  })

  it('prioridade: gcp_project_pattern > deploy_project > deploy_platform', () => {
    expect(
      gcpFamilyOf(
        n({
          id: 'svc:x',
          type: 'service',
          label: 'x',
          attrs: {
            gcp_project_pattern: 'cerc2-book-{env}-01',
            deploy_project: 'cerc2-tio-stg-01',
            deploy_platform: 'tio',
          },
        }),
      ),
    ).toBe('cerc2-book-*')

    expect(
      gcpFamilyOf(
        n({
          id: 'svc:issue',
          type: 'service',
          label: 'issue',
          attrs: { deploy_project: 'cerc2-tio-stg-01', deploy_platform: 'tio' },
        }),
      ),
    ).toBe('cerc2-tio-*')

    expect(
      gcpFamilyOf(
        n({
          id: 'svc:issue-async',
          type: 'service',
          label: 'issue-async',
          attrs: { deploy_platform: 'bk' },
        }),
      ),
    ).toBe('cerc2-book-*')

    expect(
      gcpFamilyOf(
        n({
          id: 'svc:securities-api',
          type: 'service',
          label: 'securities-api',
          attrs: {
            deploy_platform: 'tio',
            deploy_project: 'cerc2-receivables-stg-01',
          },
        }),
      ),
    ).toBe('cerc2-receivables-*')
  })

  it('topic com pattern; infra_path bk; concept não é GCP', () => {
    expect(
      gcpFamilyOf(
        n({
          id: 'topic:async-output.topic',
          type: 'topic',
          label: 'async-output',
          attrs: { gcp_project_pattern: 'cerc2-tio-{env}-01' },
        }),
      ),
    ).toBe('cerc2-tio-*')
    expect(
      gcpFamilyOf(
        n({
          id: 'topic:expiration.asset.confirm-payment.topic',
          type: 'topic',
          label: 'confirm-payment',
          attrs: { infra_path: 'environments/{env}/bk/pubsub.yaml' },
        }),
      ),
    ).toBe('cerc2-book-*')
    expect(gcpFamilyOf(n({ id: 'layout:TB001', type: 'layout', label: 'TB001' }))).toBe(
      'unscoped',
    )
    expect(
      gcpFamilyOf(n({ id: 'concept:CERC-TB001', type: 'concept', label: 'TB001' })),
    ).toBeNull()
  })
})

describe('listGcpScopes / subgraphForGcpScope', () => {
  const issue = n({
    id: 'svc:issue',
    type: 'service',
    label: 'issue',
    attrs: { deploy_project: 'cerc2-tio-stg-01' },
  })
  const issueAsync = n({
    id: 'svc:issue-async',
    type: 'service',
    label: 'issue-async',
    attrs: { deploy_platform: 'bk' },
  })
  const topic = n({
    id: 'topic:issue.topic',
    type: 'topic',
    label: 'issue',
    attrs: { gcp_project_pattern: 'cerc2-tio-{env}-01' },
  })
  const layout = n({ id: 'layout:TB001', type: 'layout', label: 'TB001' })
  const nodes = [issue, issueAsync, topic, layout]
  const edges: GraphEdge[] = [
    e('c1', 'svc:issue', 'topic:issue.topic', 'consumes'),
    e('p1', 'svc:issue', 'topic:issue-async.topic', 'publishes'),
    e('ref', 'topic:issue.topic', 'layout:TB001', 'references'),
  ]

  it('lista famílias presentes na ordem canônica (concept não gera unscoped)', () => {
    const withConcept = [
      ...nodes,
      n({ id: 'concept:X', type: 'concept', label: 'X' }),
    ]
    expect(listGcpScopes(withConcept)).toEqual(['cerc2-tio-*', 'cerc2-book-*', 'unscoped'])
  })

  it('filtro TIO inclui issue + topic; hops puxam layout; não inclui issue-async no core', () => {
    const g = subgraphForGcpScope('cerc2-tio-*', nodes, edges)
    const ids = new Set(g.nodes.map((x) => x.id))
    expect(ids.has('svc:issue')).toBe(true)
    expect(ids.has('topic:issue.topic')).toBe(true)
    expect(ids.has('layout:TB001')).toBe(true) // 1–2 hops via references
    expect(ids.has('svc:issue-async')).toBe(false)
  })

  it('filtro Book inclui só issue-async no core (sem hops para tio neste fixture)', () => {
    const g = subgraphForGcpScope('cerc2-book-*', nodes, edges)
    expect(g.nodes.map((x) => x.id)).toEqual(['svc:issue-async'])
  })
})
