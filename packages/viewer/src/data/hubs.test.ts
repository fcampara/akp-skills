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
