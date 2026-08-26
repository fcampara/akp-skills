import { describe, expect, it } from 'vitest'
import { mapGraphEdgesToFlow, resolvePlatform, toFlowElements } from '../layout/elkLayout'
import type { GraphEdge, GraphNode } from '../types'

function edge(
  partial: Pick<GraphEdge, 'id' | 'from' | 'to' | 'type'> & Partial<GraphEdge>,
): GraphEdge {
  return {
    source: 'test',
    confidence: 'validated',
    ...partial,
  }
}

function node(
  partial: Partial<GraphNode> & Pick<GraphNode, 'id' | 'type' | 'label'>,
): GraphNode {
  return { domain: null, source: 'test.md', tags: [], attrs: {}, ...partial }
}

describe('resolvePlatform', () => {
  it('usa só deploy_platform; sem o campo não inventa tio/bk/shared', () => {
    expect(
      resolvePlatform(
        node({
          id: 'svc:sync',
          type: 'service',
          label: 'sync',
          attrs: { deploy_platform: 'tio' },
        }),
      ),
    ).toBe('tio')
    expect(
      resolvePlatform(
        node({
          id: 'svc:issue-async',
          type: 'service',
          label: 'issue-async',
        }),
      ),
    ).toBeNull()
    expect(
      resolvePlatform(node({ id: 'topic:x', type: 'topic', label: 'x' })),
    ).toBeNull()
    expect(
      resolvePlatform(node({ id: 'lib:y', type: 'library', label: 'y' })),
    ).toBeNull()
  })

  it('toFlowElements sem deploy_platform fica plano (sem platformGroup)', () => {
    const { nodes, byPlatform } = toFlowElements(
      [node({ id: 'svc:orphan', type: 'service', label: 'orphan' })],
      [],
      new Set(),
    )
    expect(byPlatform.size).toBe(0)
    expect(nodes.some((n) => n.type === 'platformGroup')).toBe(false)
    expect(nodes).toHaveLength(1)
    expect(nodes[0].parentId).toBeUndefined()
  })
})

describe('mapGraphEdgesToFlow', () => {
  it('inverts consumes so arrow points at the consumer (message flow)', () => {
    const flow = mapGraphEdgesToFlow([
      edge({
        id: 'e1',
        from: 'svc:issue-async',
        to: 'topic:issue-async.topic',
        type: 'consumes',
      }),
    ])
    expect(flow[0].source).toBe('topic:issue-async.topic')
    expect(flow[0].target).toBe('svc:issue-async')
    expect(flow[0].label).toBe('consumes')
  })

  it('keeps publishes direction (publisher → topic)', () => {
    const flow = mapGraphEdgesToFlow([
      edge({
        id: 'e2',
        from: 'svc:issue',
        to: 'topic:issue-async.topic',
        type: 'publishes',
      }),
    ])
    expect(flow[0].source).toBe('svc:issue')
    expect(flow[0].target).toBe('topic:issue-async.topic')
  })
})
