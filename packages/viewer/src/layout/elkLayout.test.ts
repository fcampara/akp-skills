import { describe, expect, it } from 'vitest'
import { mapGraphEdgesToFlow } from '../layout/elkLayout'
import type { GraphEdge } from '../types'

function edge(
  partial: Pick<GraphEdge, 'id' | 'from' | 'to' | 'type'> & Partial<GraphEdge>,
): GraphEdge {
  return {
    source: 'test',
    confidence: 'validated',
    ...partial,
  }
}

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
