import type { GraphEdge, GraphMeta, GraphNode } from '../types'

export let allNodes: GraphNode[] = []
export let allEdges: GraphEdge[] = []
export let graphMeta: GraphMeta = {
  generated_at: '',
  generator: '',
  counts: { nodes: 0, edges: 0, by_type: {} },
  note: '',
}

/** Ordem canônica das famílias GCP no select. */
export const GCP_SCOPE_ORDER = [
  'cerc2-tio-*',
  'cerc2-book-*',
  'cerc2-tioplatform-*',
  'cerc2-publica-*',
  'cerc2-cad-*',
  'cerc2-receivables-*',
  'unscoped',
] as const

export type GcpScope = (typeof GCP_SCOPE_ORDER)[number] | string

export const GCP_SCOPE_LABELS: Record<string, string> = {
  '*': 'Todos os projetos',
  'cerc2-tio-*': 'TIO (cerc2-tio-*)',
  'cerc2-book-*': 'Book (cerc2-book-*)',
  'cerc2-tioplatform-*': 'TIO Platform (cerc2-tioplatform-*)',
  'cerc2-publica-*': 'Publica (cerc2-publica-*)',
  'cerc2-cad-*': 'Cadastra (cerc2-cad-*)',
  'cerc2-receivables-*': 'Receivables (cerc2-receivables-*)',
  unscoped: 'Sem GCP (unscoped)',
}

const PLATFORM_TO_GCP: Record<string, string> = {
  tio: 'cerc2-tio-*',
  bk: 'cerc2-book-*',
  publica: 'cerc2-publica-*',
  cadastra: 'cerc2-cad-*',
}

/** Só estes tipos entram no select GCP (concepts/analysis não são projeto). */
export const GCP_NODE_TYPES = new Set([
  'service',
  'topic',
  'api',
  'database',
  'layout',
])

/** Normaliza pattern/projeto STG → família `cerc2-<família>-*`. */
export function normalizeGcpProject(raw: string): string | null {
  const s = raw.trim().toLowerCase()
  if (!s) return null
  // cerc2-tio-{env}-01 | cerc2-tio-* | cerc2-tio-stg-01
  const m = s.match(/^(cerc2-[a-z0-9]+)(?:-\*|-(?:stg|int|prd|dev|hml)-?\d*|-\{env\}-\d+)?$/i)
  if (m) return `${m[1]}-*`
  const loose = s.match(/^(cerc2-[a-z0-9]+)/)
  return loose ? `${loose[1]}-*` : null
}

function gcpFamilyFromInfraPath(infraPath: string): string | null {
  const p = infraPath.replace(/\\/g, '/').toLowerCase()
  if (p.includes('/bk/') || p.includes('environments/{env}/bk')) return 'cerc2-book-*'
  if (p.includes('tioplatform')) return 'cerc2-tioplatform-*'
  if (p.includes('/tio/') || p.includes('environments/{env}/tio')) return 'cerc2-tio-*'
  if (p.includes('/publica/')) return 'cerc2-publica-*'
  if (p.includes('/cad/') || p.includes('/cadastra/')) return 'cerc2-cad-*'
  return null
}

/**
 * Família GCP do nó.
 * - `null` = tipo sem identidade GCP (concept, analysis, …) — não vira “unscoped”
 * - `unscoped` = tipo deployável sem attrs/infra ainda
 */
export function gcpFamilyOf(node: GraphNode): string | null {
  if (!GCP_NODE_TYPES.has(node.type)) return null

  const pattern = node.attrs?.gcp_project_pattern
  if (typeof pattern === 'string') {
    const fam = normalizeGcpProject(pattern)
    if (fam) return fam
  }
  const project = node.attrs?.deploy_project
  if (typeof project === 'string') {
    const fam = normalizeGcpProject(project)
    if (fam) return fam
  }
  const platform = node.attrs?.deploy_platform
  if (typeof platform === 'string') {
    const mapped = PLATFORM_TO_GCP[platform.trim().toLowerCase()]
    if (mapped) return mapped
  }
  const infra = node.attrs?.infra_path
  if (typeof infra === 'string') {
    const fromInfra = gcpFamilyFromInfraPath(infra)
    if (fromInfra) return fromInfra
  }
  return 'unscoped'
}

export function listGcpScopes(nodes: GraphNode[]): string[] {
  const present = new Set<string>()
  for (const n of nodes) {
    const fam = gcpFamilyOf(n)
    if (fam) present.add(fam)
  }
  const ordered = GCP_SCOPE_ORDER.filter((k) => present.has(k))
  for (const k of present) {
    if (!ordered.includes(k as (typeof GCP_SCOPE_ORDER)[number])) ordered.push(k)
  }
  return ordered
}

export function gcpScopeLabel(scope: string): string {
  return GCP_SCOPE_LABELS[scope] ?? scope
}

/** @deprecated use listGcpScopes — mantido para callers legados */
export function listDomains(nodes: GraphNode[]): string[] {
  const set = new Set<string>()
  for (const n of nodes) {
    if (n.domain) set.add(n.domain)
  }
  return [...set].sort()
}

export function listTypes(nodes: GraphNode[]): string[] {
  return [...new Set(nodes.map((n) => n.type))].sort()
}

function expandHops(
  core: Set<string>,
  edges: GraphEdge[],
  hops: number,
): Set<string> {
  let current = new Set(core)
  for (let h = 0; h < hops; h++) {
    const next = new Set(current)
    for (const e of edges) {
      if (current.has(e.from)) next.add(e.to)
      if (current.has(e.to)) next.add(e.from)
    }
    current = next
  }
  return current
}

/** Subgrafo: nós do domínio + vizinhos a 2 hops. `domain=*` = tudo. */
export function subgraphForDomain(
  domain: string,
  nodes: GraphNode[],
  edges: GraphEdge[],
): { nodes: GraphNode[]; edges: GraphEdge[] } {
  if (domain === '*' || domain === 'all') {
    return { nodes, edges }
  }
  const byId = new Map(nodes.map((n) => [n.id, n]))
  const core = new Set(
    nodes.filter((n) => n.domain === domain || n.id === `domain:${domain}`).map((n) => n.id),
  )
  const hop2 = expandHops(core, edges, 2)
  const subNodes = [...hop2].map((id) => byId.get(id)).filter(Boolean) as GraphNode[]
  const subEdges = edges.filter((e) => hop2.has(e.from) && hop2.has(e.to))
  return { nodes: subNodes, edges: subEdges }
}

/**
 * Subgrafo por família GCP (`cerc2-tio-*`, …). `scope=*` = tudo.
 * Sync/async do mesmo domínio de negócio podem cair em projetos diferentes.
 */
export function subgraphForGcpScope(
  scope: string,
  nodes: GraphNode[],
  edges: GraphEdge[],
): { nodes: GraphNode[]; edges: GraphEdge[] } {
  if (scope === '*' || scope === 'all') {
    return { nodes, edges }
  }
  const byId = new Map(nodes.map((n) => [n.id, n]))
  const core = new Set(
    nodes.filter((n) => gcpFamilyOf(n) === scope).map((n) => n.id),
  )
  const hop2 = expandHops(core, edges, 2)
  const subNodes = [...hop2].map((id) => byId.get(id)).filter(Boolean) as GraphNode[]
  const subEdges = edges.filter((e) => hop2.has(e.from) && hop2.has(e.to))
  return { nodes: subNodes, edges: subEdges }
}

/**
 * Arestas de fluxo de mensagem (padrão limpo).
 * `processes` fica de fora no foco — vira estrela no conceito e polui o caminho.
 */
/** Fluxo de mensagem + fachada BFF (`owns` api) — inventário e Focus. */
export const FLOW_EDGE_TYPES = new Set([
  'publishes',
  'consumes',
  'depends_on',
  'via',
  'owns',
])

/** `topic|concept references layout` — layout é spec, não publisher. */
function isLayoutReferenceEdge(e: GraphEdge): boolean {
  return (
    e.type === 'references' &&
    (e.from.startsWith('layout:') || e.to.startsWith('layout:'))
  )
}

/** HTTP fachada: front/gateway → `api:` (visível no chip “só fluxo”). */
export function isHttpFacadeEdge(e: GraphEdge): boolean {
  return (
    e.type === 'integrates_with' &&
    (e.from.startsWith('api:') || e.to.startsWith('api:'))
  )
}

export function isInventoryFlowEdge(e: GraphEdge): boolean {
  return FLOW_EDGE_TYPES.has(e.type) || isLayoutReferenceEdge(e) || isHttpFacadeEdge(e)
}

/**
 * Segue o caminho da mensagem a partir de um nó:
 * - `publishes` / `depends_on` → frente
 * - em tópico: quem `consumes` (aresta svc→topic) → serviço consumidor
 *
 * Não sobe por `publishes` (não puxa outros publishers do mesmo topic),
 * senão `async-output` vira hub e engole o grafo inteiro.
 */
export function traceFlowPath(
  startId: string,
  edges: GraphEdge[],
): { nodeIds: Set<string>; edges: GraphEdge[] } {
  const flow = edges.filter((e) => FLOW_EDGE_TYPES.has(e.type))
  const nodeIds = new Set<string>([startId])
  const edgeIds = new Set<string>()
  const pathEdges: GraphEdge[] = []
  const queue = [startId]

  const pushEdge = (e: GraphEdge) => {
    if (edgeIds.has(e.id)) return
    edgeIds.add(e.id)
    pathEdges.push(e)
  }

  // Upstream imediato: quem publica neste tópico (não expandir para trás além disso)
  if (startId.startsWith('topic:')) {
    for (const e of flow) {
      if (e.to === startId && e.type === 'publishes') {
        pushEdge(e)
        nodeIds.add(e.from)
      }
    }
  }

  while (queue.length) {
    const id = queue.shift()!
    const isTopic = id.startsWith('topic:')
    const isService = id.startsWith('svc:')

    for (const e of flow) {
      if (e.from === id && (e.type === 'publishes' || e.type === 'depends_on')) {
        pushEdge(e)
        if (!nodeIds.has(e.to)) {
          nodeIds.add(e.to)
          queue.push(e.to)
        }
      }
      // Mensagem no topic → quem consome
      if (isTopic && e.to === id && e.type === 'consumes') {
        pushEdge(e)
        if (!nodeIds.has(e.from)) {
          nodeIds.add(e.from)
          queue.push(e.from)
        }
      }
      // Serviço: tópico de entrada + quem publica nele (svc/api — nunca layout)
      if (isService && e.from === id && e.type === 'consumes') {
        pushEdge(e)
        nodeIds.add(e.to)
        for (const p of flow) {
          if (p.to === e.to && p.type === 'publishes') {
            pushEdge(p)
            nodeIds.add(p.from)
          }
        }
      }
    }
  }

  return { nodeIds, edges: pathEdges }
}

export function filterEdges(
  edges: GraphEdge[],
  opts: { flowOnly: boolean; focusId: string | null },
): GraphEdge[] {
  const list = opts.flowOnly
    ? edges.filter((e) => isInventoryFlowEdge(e))
    : edges.filter((e) => e.type !== 'belongs_to')

  if (!opts.focusId) return list
  return traceFlowPath(opts.focusId, list).edges
}

export function filterNodes(
  nodes: GraphNode[],
  opts: { types: Set<string>; query: string },
): GraphNode[] {
  const q = opts.query.trim().toLowerCase()
  return nodes.filter((n) => {
    if (opts.types.size && !opts.types.has(n.type)) return false
    if (!q) return true
    const aliases = (n.attrs.aliases || []).join(' ').toLowerCase()
    const hay = `${n.id} ${n.label} ${aliases} ${n.tags.join(' ')}`.toLowerCase()
    return hay.includes(q)
  })
}

export function highlightMatch(nodes: GraphNode[], query: string): Set<string> {
  const q = query.trim().toLowerCase()
  if (!q) return new Set()
  return new Set(
    nodes
      .filter((n) => {
        const aliases = (n.attrs.aliases || []).join(' ').toLowerCase()
        return `${n.id} ${n.label} ${aliases}`.toLowerCase().includes(q)
      })
      .map((n) => n.id),
  )
}
