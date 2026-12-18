// Grafo do catálogo → elementos do Cytoscape (puro, testável sem DOM).
import type { EgoBand } from '../data/egoGraph'
import type { GraphEdge, GraphNode } from '../types'

/** Tipos desenhados, na ordem da legenda. */
export const GRAPH_TYPES = [
  { type: 'service', label: 'Serviço' },
  { type: 'api', label: 'API' },
  { type: 'database', label: 'Banco' },
  { type: 'topic', label: 'Tópico' },
  { type: 'external_system', label: 'Externo' },
  { type: 'library', label: 'Lib' },
  { type: 'concept', label: 'Conceito' },
  { type: 'domain', label: 'Domínio' },
] as const

export const TYPE_LABEL: Record<string, string> = {
  ...Object.fromEntries(GRAPH_TYPES.map((t) => [t.type, t.label])),
  analysis: 'Análise',
  guide: 'Guia',
  document: 'Documento',
  layout: 'Layout',
  event: 'Evento',
  subscription: 'Assinatura',
  participant: 'Participante',
  adr: 'ADR',
  activity: 'Atividade',
}

export function typeLabel(type: string): string {
  return TYPE_LABEL[type] ?? type
}

/** Nunca desenhados: chegam pela pesquisa e pelo "Ler documento". */
export const HIDDEN_NODE_TYPES: ReadonlySet<string> = new Set(['analysis', 'document'])
export const HIDDEN_EDGE_TYPES: ReadonlySet<string> = new Set(['documents'])

export function isDrawable(node: Pick<GraphNode, 'type'>): boolean {
  return !HIDDEN_NODE_TYPES.has(node.type)
}

/** Direção da seta: `svc -consumes-> topic` no catálogo vira tópico → consumidor (fluxo da mensagem). */
export function edgeEnds(e: Pick<GraphEdge, 'from' | 'to' | 'type'>): { source: string; target: string } {
  return e.type === 'consumes' ? { source: e.to, target: e.from } : { source: e.from, target: e.to }
}

export type CyNodeData = {
  id: string
  label: string
  type: string
  degree: number
  size: number
  /** Rótulo sempre visível (hub ou um dos nós mais ligados). */
  major: boolean
}
export type CyEdgeData = { id: string; source: string; target: string; type: string }
export type CyElements = { nodes: { data: CyNodeData }[]; edges: { data: CyEdgeData }[] }

export function nodeSize(degree: number): number {
  return Math.round(Math.min(64, 16 + 7 * Math.sqrt(degree)))
}

/**
 * Elementos do desenho. Nós ocultos e arestas `documents` ficam de fora;
 * arestas sem as duas pontas visíveis também.
 * `majorShare`: fração dos nós (os de maior grau) com rótulo na visão geral.
 */
export function buildElements(
  nodes: GraphNode[],
  edges: GraphEdge[],
  opts: { hubIds?: ReadonlySet<string>; majorShare?: number; alwaysLabel?: ReadonlySet<string> } = {},
): CyElements {
  const visible = nodes.filter(isDrawable)
  const ids = new Set(visible.map((n) => n.id))
  const seen = new Set<string>()
  const outEdges: { data: CyEdgeData }[] = []
  const degree = new Map<string, number>()
  for (const e of edges) {
    if (HIDDEN_EDGE_TYPES.has(e.type) || !ids.has(e.from) || !ids.has(e.to) || e.from === e.to) continue
    if (seen.has(e.id)) continue
    seen.add(e.id)
    const { source, target } = edgeEnds(e)
    outEdges.push({ data: { id: e.id, source, target, type: e.type } })
    degree.set(e.from, (degree.get(e.from) ?? 0) + 1)
    degree.set(e.to, (degree.get(e.to) ?? 0) + 1)
  }
  const share = opts.majorShare ?? 0.1
  const ranked = [...visible].sort((a, b) => (degree.get(b.id) ?? 0) - (degree.get(a.id) ?? 0))
  const topN = Math.max(1, Math.ceil(visible.length * share))
  const threshold = Math.max(2, degree.get(ranked[Math.min(topN, ranked.length) - 1]?.id ?? '') ?? 0)
  const outNodes = visible.map((n) => {
    const d = degree.get(n.id) ?? 0
    const major = !!opts.hubIds?.has(n.id) || !!opts.alwaysLabel?.has(n.id) || (d >= threshold && d > 0)
    return { data: { id: n.id, label: n.label || n.id, type: n.type, degree: d, size: nodeSize(d), major } }
  })
  return { nodes: outNodes, edges: outEdges }
}

/** Contagem por tipo desenhável (para a legenda). */
export function countByType(nodes: GraphNode[]): Map<string, number> {
  const out = new Map<string, number>()
  for (const n of nodes) if (isDrawable(n)) out.set(n.type, (out.get(n.type) ?? 0) + 1)
  return out
}

const BAND_COLUMN: Record<string, number> = { upstream: 0, focus: 1, downstream: 2 }

/**
 * Posições fixas do Focus: colunas quem chama → foco → chamado; `runtime` numa faixa abaixo.
 * Nós fora das faixas não recebem posição.
 */
export function bandPositions(
  bands: EgoBand[],
  visibleIds: ReadonlySet<string>,
  gap = { x: 320, y: 64 },
): Map<string, { x: number; y: number }> {
  const out = new Map<string, { x: number; y: number }>()
  let maxColumnHeight = 0
  for (const band of bands) {
    if (band.id === 'runtime') continue
    const ids = band.nodeIds.filter((id) => visibleIds.has(id) && !out.has(id))
    const col = BAND_COLUMN[band.id] ?? 1
    ids.forEach((id, i) => out.set(id, { x: col * gap.x, y: (i - (ids.length - 1) / 2) * gap.y }))
    maxColumnHeight = Math.max(maxColumnHeight, ids.length * gap.y)
  }
  const runtime = bands.find((b) => b.id === 'runtime')
  if (runtime) {
    const ids = runtime.nodeIds.filter((id) => visibleIds.has(id) && !out.has(id))
    const perRow = 6
    const y0 = maxColumnHeight / 2 + gap.y * 2
    ids.forEach((id, i) =>
      out.set(id, {
        x: gap.x + ((i % perRow) - (Math.min(perRow, ids.length) - 1) / 2) * (gap.x / 2),
        y: y0 + Math.floor(i / perRow) * gap.y * 1.5,
      }),
    )
  }
  return out
}
