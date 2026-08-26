import type { Edge, Node } from '@xyflow/react'
import { MarkerType } from '@xyflow/react'
import ELK from 'elkjs/lib/elk.bundled.js'
import type { KnowledgeNodeData } from '../components/KnowledgeNode'
import type { PlatformGroupData } from '../components/PlatformGroupNode'
import type { EgoBand, EgoBandId } from '../data/egoGraph'
import type { GraphEdge, GraphNode } from '../types'

const elk = new ELK()

const TYPE_COLOR: Record<string, string> = {
  domain: '#1e3a5f',
  concept: '#0f766e',
  library: '#4c1d95',
  service: '#b45309',
  topic: '#7c3aed',
  database: '#0f172a',
  layout: '#0369a1',
  event: '#be123c',
  participant: '#3f6212',
  api: '#c2410c',
}

/** Estilo de aresta por tipo de relação (fluxo vs runtime). */
export function edgeVisual(type: string, inferred: boolean): {
  stroke: string
  strokeWidth: number
  strokeDasharray?: string
} {
  const base =
    type === 'uses'
      ? { stroke: '#0f172a', strokeWidth: 2, strokeDasharray: '2 4' }
      : type === 'owns'
        ? { stroke: '#c2410c', strokeWidth: 2 }
        : type === 'via'
          ? { stroke: '#6d28d9', strokeWidth: 2, strokeDasharray: '4 3' }
          : type === 'processes'
            ? { stroke: '#0369a1', strokeWidth: 2.2 }
            : type === 'publishes'
              ? { stroke: '#7c3aed', strokeWidth: 2.2 }
              : type === 'consumes'
                ? { stroke: '#b45309', strokeWidth: 2.2 }
                : type === 'depends_on' || type === 'integrates_with'
                  ? { stroke: '#64748b', strokeWidth: 1.6, strokeDasharray: '6 4' }
                  : { stroke: '#334155', strokeWidth: 2 }

  if (inferred) {
    return {
      ...base,
      stroke: '#94a3b8',
      strokeDasharray: base.strokeDasharray ?? '5 4',
    }
  }
  return base
}

export function nodeColor(type: string): string {
  return TYPE_COLOR[type] || '#475569'
}

export type FlowNode =
  | Node<KnowledgeNodeData, 'knowledge'>
  | Node<PlatformGroupData, 'platformGroup'>

const PLATFORM_META: Record<string, { label: string; subtitle: string }> = {
  tio: {
    label: 'Platform · TIO',
    subtitle: 'GCP cerc2-tio-* · Pub/Sub / sync apps',
  },
  bk: {
    label: 'Platform · Book (bk)',
    subtitle: 'GCP cerc2-book-* · async apps',
  },
  shared: {
    label: 'Shared',
    subtitle: 'Libs / cross-platform',
  },
}

/** Decide em qual Sub Flow (plataforma) o nó entra. */
export function resolvePlatform(n: GraphNode): string {
  const explicit = n.attrs?.deploy_platform
  if (typeof explicit === 'string' && explicit.trim()) return explicit.trim()
  if (n.type === 'topic' || n.type === 'layout') return 'tio'
  if (n.type === 'library') return 'shared'
  if (n.id.startsWith('domain:')) return 'shared'
  if (n.type === 'service' && n.id.includes('-async')) return 'bk'
  if (n.type === 'service') return 'tio'
  return 'shared'
}

function nodeSize(n: GraphNode): { w: number; h: number } {
  const hasStack = Array.isArray(n.attrs.stack) && n.attrs.stack.length > 0
  return { w: 200, h: hasStack ? 92 : 58 }
}

export function toFlowElements(
  gNodes: GraphNode[],
  gEdges: GraphEdge[],
  highlighted: Set<string>,
): { nodes: FlowNode[]; edges: Edge[]; byPlatform: Map<string, GraphNode[]> } {
  const byPlatform = new Map<string, GraphNode[]>()
  for (const n of gNodes) {
    if (n.type === 'domain') continue // domínio vira ruído dentro do subflow de plataforma
    const p = resolvePlatform(n)
    if (!byPlatform.has(p)) byPlatform.set(p, [])
    byPlatform.get(p)!.push(n)
  }

  const nodes: FlowNode[] = []
  for (const [platform, members] of byPlatform) {
    const meta = PLATFORM_META[platform] || {
      label: `Platform · ${platform}`,
      subtitle: '',
    }
    const products = [
      ...new Set(
        members
          .map((m) => m.attrs.deploy_product)
          .filter((x): x is string => typeof x === 'string' && !!x),
      ),
    ]
    nodes.push({
      id: `group:platform:${platform}`,
      type: 'platformGroup',
      position: { x: 0, y: 0 },
      data: {
        label: meta.label,
        subtitle: products.length
          ? `${meta.subtitle} · product: ${products.join(', ')}`
          : meta.subtitle,
        platform,
      },
      style: { width: 420, height: 320 },
    })

    for (const n of members) {
      nodes.push({
        id: n.id,
        type: 'knowledge',
        position: { x: 0, y: 0 },
        parentId: `group:platform:${platform}`,
        extent: 'parent',
        data: {
          label: n.label,
          nodeType: n.type,
          domain: n.domain,
          stub: Boolean(n.attrs.stub),
          confidence: n.attrs.confidence,
          highlighted: highlighted.has(n.id),
          source: n.source,
          stack: Array.isArray(n.attrs.stack) ? (n.attrs.stack as string[]) : undefined,
          raw: n,
        },
      })
    }
  }

  const edges = mapGraphEdgesToFlow(gEdges)

  return { nodes, edges, byPlatform }
}

const BAND_Y: Record<EgoBandId, number> = {
  upstream: 0,
  focus: 160,
  downstream: 320,
  runtime: 520,
}

/**
 * Catálogo SSOT: `svc -consumes-> topic` (sujeito = consumidor).
 * No canvas desenhamos fluxo de mensagem: topic → consumidor (seta “para mim”).
 * `publishes` / demais: from → to sem inverter.
 */
export function mapGraphEdgesToFlow(gEdges: GraphEdge[]): Edge[] {
  return gEdges.map((e) => {
    const reverseForMessageFlow = e.type === 'consumes'
    const source = reverseForMessageFlow ? e.to : e.from
    const target = reverseForMessageFlow ? e.from : e.to
    const inferred = e.confidence === 'inferred'
    const visual = edgeVisual(e.type, inferred)
    const fullLabel =
      e.type === 'via' ? `via ${e.viaLabel || e.viaTopic || 'topic'}` : e.type
    const isUses = e.type === 'uses'
    return {
      id: e.id,
      source,
      target,
      // `via` sem label por padrão — GraphCanvas mostra no hover/seleção
      label: e.type === 'via' ? undefined : fullLabel,
      data: { fullLabel, edgeType: e.type },
      type: isUses ? 'smoothstep' : 'default',
      animated: inferred || e.type === 'via',
      markerEnd: { type: MarkerType.ArrowClosed, width: 18, height: 18, color: visual.stroke },
      style: {
        stroke: visual.stroke,
        strokeWidth: visual.strokeWidth,
        strokeDasharray: visual.strokeDasharray,
        opacity: isUses ? 0.45 : 1,
      },
      labelStyle: { fontSize: 10, fill: '#0f172a', fontWeight: 600 },
      labelBgStyle: { fill: '#f8fafc', fillOpacity: 0.92 },
      labelBgPadding: [3, 5] as [number, number],
      labelBgBorderRadius: 4,
      zIndex: isUses ? 2 : 3,
    }
  })
}

const MESSAGE_EDGE_TYPES = new Set(['publishes', 'consumes', 'via', 'depends_on', 'owns'])

const PIPELINE_ELK_OPTS: Record<string, string> = {
  'elk.algorithm': 'layered',
  'elk.direction': 'RIGHT',
  'elk.padding': '[top=24,left=24,bottom=24,right=24]',
  'elk.spacing.nodeNode': '48',
  'elk.spacing.edgeNode': '28',
  'elk.spacing.edgeEdge': '18',
  'elk.layered.spacing.nodeNodeBetweenLayers': '72',
  'elk.layered.spacing.edgeNodeBetweenLayers': '36',
  'elk.layered.crossingMinimization.strategy': 'LAYER_SWEEP',
  'elk.layered.nodePlacement.strategy': 'NETWORK_SIMPLEX',
  'elk.layered.thoroughness': '40',
  'elk.layered.considerModelOrder.strategy': 'NODES_AND_EDGES',
}

/** Inventário flat (sem Sub Flows) — layout semântico posiciona. */
export function toFlowElementsFlat(
  gNodes: GraphNode[],
  gEdges: GraphEdge[],
  highlighted: Set<string>,
  hubIds: Set<string> = new Set(),
): { nodes: FlowNode[]; edges: Edge[] } {
  const nodes: FlowNode[] = gNodes
    .filter((n) => n.type !== 'domain')
    .map((n) => ({
      id: n.id,
      type: 'knowledge' as const,
      position: { x: 0, y: 0 },
      data: {
        label: n.label,
        nodeType: n.type,
        domain: n.domain,
        stub: Boolean(n.attrs.stub),
        confidence: n.attrs.confidence,
        highlighted: highlighted.has(n.id),
        hub: hubIds.has(n.id),
        source: n.source,
        stack: Array.isArray(n.attrs.stack) ? (n.attrs.stack as string[]) : undefined,
        raw: n,
      },
    }))

  return { nodes, edges: mapGraphEdgesToFlow(gEdges) }
}

/**
 * Layout inventário: ELK só no fluxo de mensagem; databases num trilho abaixo,
 * ancorados perto dos serviços que os `uses` (evita competir por coluna com a pipeline).
 */
export async function layoutSemanticWithElk(
  nodes: FlowNode[],
  edges: Edge[],
): Promise<FlowNode[]> {
  if (!nodes.length) return nodes

  const knowledge = nodes.filter(
    (n): n is Node<KnowledgeNodeData, 'knowledge'> => n.type === 'knowledge',
  )
  const dbs = knowledge.filter((n) => n.data.nodeType === 'database')
  const pipeline = knowledge.filter((n) => n.data.nodeType !== 'database')
  const dbIds = new Set(dbs.map((n) => n.id))

  const messageEdges = edges.filter((e) => {
    const t = String((e.data as { edgeType?: string } | undefined)?.edgeType || e.label || '')
    if (!MESSAGE_EDGE_TYPES.has(t)) return false
    if (dbIds.has(e.source) || dbIds.has(e.target)) return false
    return pipeline.some((n) => n.id === e.source) && pipeline.some((n) => n.id === e.target)
  })

  const posById = new Map<string, { x: number; y: number }>()
  let pipelineBottom = 0
  let pipelineRight = 0

  if (pipeline.length) {
    const elkGraph = {
      id: 'semantic-pipeline',
      layoutOptions: PIPELINE_ELK_OPTS,
      children: pipeline.map((k) => {
        const size = nodeSize(k.data.raw)
        return { id: k.id, width: size.w, height: size.h }
      }),
      edges: messageEdges.map((e) => ({
        id: e.id,
        sources: [e.source],
        targets: [e.target],
      })),
    }
    const laid = await elk.layout(elkGraph)
    for (const c of laid.children || []) {
      const x = c.x || 0
      const y = c.y || 0
      const w = c.width || 200
      const h = c.height || 58
      posById.set(c.id, { x, y })
      pipelineBottom = Math.max(pipelineBottom, y + h)
      pipelineRight = Math.max(pipelineRight, x + w)
    }
  }

  if (dbs.length) {
    const uses = edges.filter((e) => {
      const t = String((e.data as { edgeType?: string } | undefined)?.edgeType || '')
      return t === 'uses' && dbIds.has(e.target)
    })

    type DbPlace = { id: string; preferX: number; size: { w: number; h: number } }
    const placements: DbPlace[] = dbs.map((db) => {
      const size = nodeSize(db.data.raw)
      const userXs = uses
        .filter((e) => e.target === db.id)
        .map((e) => posById.get(e.source)?.x)
        .filter((x): x is number => typeof x === 'number')
      const preferX =
        userXs.length > 0
          ? userXs.reduce((a, b) => a + b, 0) / userXs.length
          : pipelineRight / 2
      return { id: db.id, preferX, size }
    })

    placements.sort((a, b) => a.preferX - b.preferX || a.id.localeCompare(b.id))

    const railTop = Math.max(pipelineBottom + 96, 120)
    const gap = 28
    const maxW = Math.max(pipelineRight + 48, 960)
    let nextX = 24
    let y = railTop
    let rowH = 0
    for (const p of placements) {
      // Ancora perto dos users (`preferX`), sem colidir com o DB anterior
      let x = Math.max(nextX, Math.round(p.preferX))
      if (x + p.size.w > maxW && nextX > 24) {
        nextX = 24
        y += rowH + gap
        rowH = 0
        x = Math.max(nextX, Math.round(p.preferX))
        if (x + p.size.w > maxW) x = 24
      }
      posById.set(p.id, { x, y })
      nextX = x + p.size.w + gap
      rowH = Math.max(rowH, p.size.h)
    }
  }

  return nodes.map((n) => {
    const p = posById.get(n.id)
    return p ? { ...n, position: p } : n
  })
}

/** Flow nodes/edges para ego-grafo Focus (sem platform groups). */
export function toFlowElementsFocus(
  gNodes: GraphNode[],
  gEdges: GraphEdge[],
  _bands: EgoBand[],
  opts: { focusId: string; selectedId: string | null; hubIds: Set<string> },
): { nodes: FlowNode[]; edges: Edge[] } {
  void _bands
  void opts.selectedId

  const nodes: FlowNode[] = gNodes
    .filter((n) => n.type !== 'domain')
    .map((n) => ({
      id: n.id,
      type: 'knowledge' as const,
      position: { x: 0, y: 0 },
      data: {
        label: n.label,
        nodeType: n.type,
        domain: n.domain,
        stub: Boolean(n.attrs.stub),
        confidence: n.attrs.confidence,
        highlighted: n.id === opts.focusId,
        hub: opts.hubIds.has(n.id),
        source: n.source,
        stack: Array.isArray(n.attrs.stack) ? (n.attrs.stack as string[]) : undefined,
        raw: n,
      },
    }))

  return { nodes, edges: mapGraphEdgesToFlow(gEdges) }
}

/** Layout Elk por faixa (RIGHT dentro de cada banda; Y empilhado). */
export async function layoutFocusWithElk(
  nodes: FlowNode[],
  edges: Edge[],
  bands: EgoBand[],
): Promise<FlowNode[]> {
  if (!nodes.length) return nodes

  const knowledgeNodes = nodes.filter(
    (n): n is Node<KnowledgeNodeData, 'knowledge'> => n.type === 'knowledge',
  )
  const posById = new Map<string, { x: number; y: number }>()

  for (const band of bands) {
    const bandIds = new Set(band.nodeIds)
    const bandNodes = knowledgeNodes.filter((n) => bandIds.has(n.id))
    if (!bandNodes.length) continue

    const bandEdges = edges.filter(
      (e) => bandIds.has(e.source) && bandIds.has(e.target),
    )

    const elkGraph = {
      id: `band:${band.id}`,
      layoutOptions: {
        ...PIPELINE_ELK_OPTS,
        'elk.layered.spacing.nodeNodeBetweenLayers': '56',
      },
      children: bandNodes.map((k) => {
        const size = nodeSize(k.data.raw)
        return { id: k.id, width: size.w, height: size.h }
      }),
      edges: bandEdges.map((e) => ({
        id: e.id,
        sources: [e.source],
        targets: [e.target],
      })),
    }

    const laid = await elk.layout(elkGraph)
    const offsetY = BAND_Y[band.id]
    for (const c of laid.children || []) {
      posById.set(c.id, { x: c.x || 0, y: (c.y || 0) + offsetY })
    }
  }

  return nodes.map((n) => {
    const p = posById.get(n.id)
    return p ? { ...n, position: p } : n
  })
}

/** Layout hierárquico Elk → Sub Flows (parent/child). */
export async function layoutWithElk(nodes: FlowNode[], edges: Edge[]): Promise<FlowNode[]> {
  if (!nodes.length) return nodes

  const groups = nodes.filter((n) => n.type === 'platformGroup')
  const children = nodes.filter((n) => n.type === 'knowledge') as Node<KnowledgeNodeData, 'knowledge'>[]

  const elkChildren = groups.map((g) => {
    const kids = children.filter((c) => c.parentId === g.id)
    return {
      id: g.id,
      layoutOptions: {
        'elk.algorithm': 'layered',
        'elk.direction': 'RIGHT',
        'elk.padding': '[top=48,left=24,bottom=24,right=24]',
        'elk.spacing.nodeNode': '36',
        'elk.layered.spacing.nodeNodeBetweenLayers': '48',
      },
      children: kids.map((k) => {
        const size = nodeSize(k.data.raw)
        return { id: k.id, width: size.w, height: size.h }
      }),
      edges: edges
        .filter((e) => kids.some((k) => k.id === e.source) && kids.some((k) => k.id === e.target))
        .map((e) => ({
          id: e.id,
          sources: [e.source],
          targets: [e.target],
        })),
    }
  })

  // edges entre grupos (só referência no root; layout relativo já cuida dos internos)
  const crossEdges = edges.filter((e) => {
    const a = children.find((c) => c.id === e.source)
    const b = children.find((c) => c.id === e.target)
    return a && b && a.parentId !== b.parentId
  })

  const root = {
    id: 'root',
    layoutOptions: {
      'elk.algorithm': 'layered',
      'elk.direction': 'RIGHT',
      'elk.spacing.nodeNode': '80',
      'elk.layered.spacing.nodeNodeBetweenLayers': '100',
    },
    children: elkChildren,
    edges: crossEdges.map((e) => {
      const a = children.find((c) => c.id === e.source)!
      const b = children.find((c) => c.id === e.target)!
      return {
        id: `cross:${e.id}`,
        sources: [a.parentId!],
        targets: [b.parentId!],
      }
    }),
  }

  const laid = await elk.layout(root)
  const groupPos = new Map<string, { x: number; y: number; w: number; h: number }>()
  const childPos = new Map<string, { x: number; y: number }>()

  for (const g of laid.children || []) {
    groupPos.set(g.id, {
      x: g.x || 0,
      y: g.y || 0,
      w: Math.max(g.width || 420, 360),
      h: Math.max(g.height || 280, 220),
    })
    for (const c of g.children || []) {
      childPos.set(c.id, { x: c.x || 0, y: c.y || 0 })
    }
  }

  return nodes.map((n) => {
    if (n.type === 'platformGroup') {
      const p = groupPos.get(n.id)
      if (!p) return n
      return {
        ...n,
        position: { x: p.x, y: p.y },
        style: { ...n.style, width: p.w, height: p.h },
      }
    }
    const p = childPos.get(n.id)
    return {
      ...n,
      position: p || n.position,
    }
  })
}
