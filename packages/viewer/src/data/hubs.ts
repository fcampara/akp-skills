import type { GraphNode } from '../types'

export function resolveHubIds(nodes: GraphNode[]): Set<string> {
  const set = new Set<string>()
  for (const n of nodes) {
    if (n.attrs?.hub === true || n.attrs?.role === 'egress') {
      set.add(n.id)
    }
  }
  return set
}
