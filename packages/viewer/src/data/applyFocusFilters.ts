import type { GraphEdge, GraphNode } from '../types'
import { FLOW_EDGE_TYPES, isHttpFacadeEdge } from './graph'
import type { EgoGraphResult } from './egoGraph'
import { projectHiddenTopics, topicsAreHidden } from './projectHiddenTopics'

/** Fluxo no Focus: mensagem/fachada + processes (vínculo layout→tópico). */
const FOCUS_FLOW_EDGE_TYPES = new Set([...FLOW_EDGE_TYPES, 'processes'])

function isLayoutReferenceEdge(e: GraphEdge): boolean {
  return (
    e.type === 'references' &&
    (e.from.startsWith('layout:') || e.to.startsWith('layout:'))
  )
}

export type FocusFilterOpts = {
  types: Set<string>
  focusId: string
  flowEdgesOnly: boolean
  hubIds?: Set<string>
}

function isDbEndpoint(edge: GraphEdge, nodeById: Map<string, GraphNode>): boolean {
  const from = nodeById.get(edge.from)
  const to = nodeById.get(edge.to)
  return from?.type === 'database' || to?.type === 'database'
}

/**
 * Aplica chips TIPOS + “só fluxo” sobre o ego já montado.
 * Sempre preserva o serviço âncora (`focusId`).
 * Com tópicos ocultos: hubs ficam; demais viram arestas `via` (publisher→consumer).
 * Com `flowEdgesOnly`, mantém `uses` se o nó `database` estiver visível (não órfão).
 */
export function applyFocusFilters(
  ego: EgoGraphResult,
  opts: FocusFilterOpts,
): EgoGraphResult {
  const { types, focusId, flowEdgesOnly, hubIds = new Set() } = opts
  const hideTopics = topicsAreHidden(types)

  let nodes = ego.nodes.filter((n) => n.id === focusId || types.has(n.type))

  const visibleIds = new Set(nodes.map((n) => n.id))
  let edges = ego.edges.filter((e) => visibleIds.has(e.from) && visibleIds.has(e.to))

  const projected = projectHiddenTopics(nodes, edges, {
    hideTopics,
    hubIds,
    catalogEdges: ego.edges,
    catalogNodes: ego.nodes,
  })
  nodes = projected.nodes
  edges = projected.edges

  const nodeById = new Map(nodes.map((n) => [n.id, n]))
  const nodeIds = new Set(nodeById.keys())

  if (flowEdgesOnly) {
    edges = edges.filter(
      (e) =>
        FOCUS_FLOW_EDGE_TYPES.has(e.type) ||
        isLayoutReferenceEdge(e) ||
        isHttpFacadeEdge(e) ||
        (e.type === 'uses' && isDbEndpoint(e, nodeById)),
    )
  }

  const bands = ego.bands.map((band) => ({
    ...band,
    nodeIds: band.nodeIds.filter((id) => nodeIds.has(id)),
  }))

  for (const n of nodes) {
    if (!n.id.startsWith('topic:')) continue
    const inBand = bands.some((b) => b.nodeIds.includes(n.id))
    if (!inBand) {
      const downstream = bands.find((b) => b.id === 'downstream')
      downstream?.nodeIds.push(n.id)
    }
  }

  const ordered: GraphNode[] = []
  const seen = new Set<string>()
  for (const band of bands) {
    for (const id of band.nodeIds) {
      if (seen.has(id)) continue
      const node = nodeById.get(id)
      if (node) {
        ordered.push(node)
        seen.add(node.id)
      }
    }
  }
  for (const node of nodes) {
    if (!seen.has(node.id)) ordered.push(node)
  }

  return {
    nodes: ordered,
    edges,
    bands,
    hubsCut: ego.hubsCut.filter((id) => nodeIds.has(id)),
  }
}
