import type { GraphEdge, GraphNode } from '../types'

/** Aresta derivada no viewer — não existe no edges.yaml. */
export type ViaGraphEdge = GraphEdge & {
  type: 'via'
  viaTopic: string
  viaLabel: string
}

export function topicsAreHidden(selectedTypes: Set<string>): boolean {
  return !selectedTypes.has('topic')
}

export function shortTopicLabel(topicId: string, node?: GraphNode | null): string {
  const raw = (node?.label || topicId.replace(/^topic:/, '')).trim()
  const cleaned = raw
    .replace(/^depositaria\./, '')
    .replace(/^tio\./, '')
    .replace(/\.topic$/i, '')
  // Preferir o último segmento significativo (menos poluição no hover)
  const parts = cleaned.split('.').filter(Boolean)
  const short = parts.length > 2 ? parts.slice(-2).join('.') : cleaned
  return short.length > 36 ? `${short.slice(0, 33)}…` : short
}

/**
 * Quando tópicos estão ocultos:
 * - hubs (`hubIds`) permanecem como nós + publishes/consumes;
 * - demais tópicos colapsam em arestas derivadas publisher → consumer (`via`).
 */
export function projectHiddenTopics(
  nodes: GraphNode[],
  /** Arestas já restritas aos endpoints visíveis (sem tópicos ocultos). */
  visibleEdges: GraphEdge[],
  opts: {
    hideTopics: boolean
    hubIds: Set<string>
    /** Catálogo completo do subgrafo (ainda com publishes/consumes → topic). */
    catalogEdges: GraphEdge[]
    catalogNodes: GraphNode[]
  },
): { nodes: GraphNode[]; edges: GraphEdge[] } {
  if (!opts.hideTopics) {
    return { nodes, edges: visibleEdges }
  }

  const catalogById = new Map(opts.catalogNodes.map((n) => [n.id, n]))
  const nodeById = new Map(nodes.map((n) => [n.id, n]))
  const visibleIds = new Set(nodeById.keys())

  // Hubs que participam do catálogo: reintroduzir se um svc visível publica/consome
  for (const hubId of opts.hubIds) {
    if (!hubId.startsWith('topic:')) continue
    const hubNode = catalogById.get(hubId)
    if (!hubNode) continue
    const touchesVisible = opts.catalogEdges.some(
      (e) =>
        (e.type === 'publishes' || e.type === 'consumes') &&
        e.to === hubId &&
        visibleIds.has(e.from),
    )
    if (touchesVisible && !nodeById.has(hubId)) {
      nodeById.set(hubId, hubNode)
      visibleIds.add(hubId)
    }
  }

  const resultNodes = [...nodeById.values()]
  const resultEdgeIds = new Set<string>()
  const resultEdges: GraphEdge[] = []

  const push = (edge: GraphEdge) => {
    if (resultEdgeIds.has(edge.id)) return
    if (!visibleIds.has(edge.from) || !visibleIds.has(edge.to)) return
    resultEdgeIds.add(edge.id)
    resultEdges.push(edge)
  }

  // Mantém arestas que não dependem de tópico colapsado
  for (const edge of visibleEdges) {
    push(edge)
  }

  // Arestas publish/consume com hubs visíveis (podem ter sumido do visibleEdges)
  for (const edge of opts.catalogEdges) {
    if (edge.type !== 'publishes' && edge.type !== 'consumes') continue
    if (!opts.hubIds.has(edge.to)) continue
    push(edge)
  }

  // Índice topic → pubs / cons (só tópicos não-hub)
  const pubsByTopic = new Map<string, GraphEdge[]>()
  const consByTopic = new Map<string, GraphEdge[]>()

  for (const edge of opts.catalogEdges) {
    if (edge.type === 'publishes' && edge.to.startsWith('topic:')) {
      if (opts.hubIds.has(edge.to)) continue
      if (!visibleIds.has(edge.from)) continue
      const list = pubsByTopic.get(edge.to) || []
      list.push(edge)
      pubsByTopic.set(edge.to, list)
    }
    if (edge.type === 'consumes' && edge.to.startsWith('topic:')) {
      if (opts.hubIds.has(edge.to)) continue
      if (!visibleIds.has(edge.from)) continue
      const list = consByTopic.get(edge.to) || []
      list.push(edge)
      consByTopic.set(edge.to, list)
    }
  }

  const topics = new Set([...pubsByTopic.keys(), ...consByTopic.keys()])
  for (const topicId of topics) {
    const pubs = pubsByTopic.get(topicId) || []
    const cons = consByTopic.get(topicId) || []
    if (!pubs.length || !cons.length) continue

    const label = shortTopicLabel(topicId, catalogById.get(topicId))
    for (const pub of pubs) {
      for (const con of cons) {
        if (pub.from === con.from) continue
        const via: ViaGraphEdge = {
          id: `e:via:${pub.from}->${con.from}:${topicId}`,
          from: pub.from,
          to: con.from,
          type: 'via',
          source: 'viewer:projectHiddenTopics',
          confidence:
            pub.confidence === 'validated' && con.confidence === 'validated'
              ? 'validated'
              : 'inferred',
          viaTopic: topicId,
          viaLabel: label,
        }
        push(via)
      }
    }
  }

  return { nodes: resultNodes, edges: resultEdges }
}
