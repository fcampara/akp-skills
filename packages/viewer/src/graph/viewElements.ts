// Construtor puro dos elementos da visão geral (view.json): modos Por camada e Por domínio.
// Regras portadas do modelo aprovado (template.html): coluna = camada (service) ou kind;
// ordem das colunas fixa; dentro da coluna analisados antes de "sem análise", depois
// domínio, depois grau desc.
import type { ViewData, ViewEdge, ViewNode } from '../types'

export type ViewMode = 'camadas' | 'dominios'

export const VIEW_COLUMNS = [
  'frontend',
  'borda',
  'bff',
  'backend',
  'ferramenta',
  'api',
  'banco',
  'topico',
  'terceiro',
  'plataforma',
] as const
export type ViewColumn = (typeof VIEW_COLUMNS)[number]

export const COLUMN_TITLE: Record<ViewColumn, string> = {
  frontend: 'Frontend',
  borda: 'Borda / proxy',
  bff: 'BFF',
  backend: 'Backend',
  ferramenta: 'Ferramentas',
  api: 'API compartilhada',
  banco: 'Banco compartilhado',
  topico: 'Tópico',
  terceiro: 'Terceiros',
  plataforma: 'Plataforma',
}

/** Variável de cor (tokens.css) de cada coluna. */
export const COLUMN_COLOR_VAR: Record<ViewColumn, string> = {
  frontend: '--fe',
  borda: '--borda',
  bff: '--bff',
  backend: '--be',
  ferramenta: '--tool',
  api: '--api',
  banco: '--db',
  topico: '--topic',
  terceiro: '--ext',
  plataforma: '--plat',
}

/** Chave da legenda para o nó "sem análise" (filtro à parte das colunas). */
export const STUB_KEY = 'sem-analise'
export const NO_DOMAIN = 'sem-dominio'

const COLUMN_SET = new Set<string>(VIEW_COLUMNS)

export function columnOf(n: ViewNode): ViewColumn {
  const c = n.kind === 'service' ? n.camada ?? 'backend' : n.kind
  return (COLUMN_SET.has(c) ? c : 'backend') as ViewColumn
}

export const isStub = (n: ViewNode) => n.status === 'sem análise'

/** Grau por nó contando todas as arestas do view.json (igual ao modelo). */
export function viewDegrees(edges: ViewEdge[]): Map<string, number> {
  const deg = new Map<string, number>()
  for (const e of edges) {
    deg.set(e.source, (deg.get(e.source) ?? 0) + 1)
    deg.set(e.target, (deg.get(e.target) ?? 0) + 1)
  }
  return deg
}

export type ViewFilter = {
  /** "Mostrar plataforma": nós `hidden` e arestas `infra`. */
  showPlatform: boolean
  /** Colunas e/ou STUB_KEY desligados na legenda. */
  off?: ReadonlySet<string>
}

/** Nós e arestas visíveis com os controles atuais. */
export function visibleView(data: ViewData, f: ViewFilter): { nodes: ViewNode[]; edges: ViewEdge[] } {
  const off = f.off ?? new Set<string>()
  const nodes = data.nodes.filter(
    (n) => (f.showPlatform || !n.hidden) && !off.has(columnOf(n)) && !(isStub(n) && off.has(STUB_KEY)),
  )
  const ids = new Set(nodes.map((n) => n.id))
  const edges = data.edges.filter((e) => (f.showPlatform || !e.infra) && ids.has(e.source) && ids.has(e.target))
  return { nodes, edges }
}

/** Contagem por chave da legenda (colunas + sem análise), respeitando só "Mostrar plataforma". */
export function legendCounts(data: ViewData, showPlatform: boolean): Map<string, number> {
  const out = new Map<string, number>()
  for (const n of data.nodes) {
    if (!showPlatform && n.hidden) continue
    const c = columnOf(n)
    out.set(c, (out.get(c) ?? 0) + 1)
    if (isStub(n)) out.set(STUB_KEY, (out.get(STUB_KEY) ?? 0) + 1)
  }
  return out
}

export type Point = { x: number; y: number }
export type ColumnGroup = { column: ViewColumn; title: string; nodeIds: string[] }

const PER_COL = 16
const COL_W = 190
const COL_GAP = 90
const ROW_H = 58
const TOP = 70

/** Colunas presentes, na ordem do contrato, com os nós já ordenados. */
export function layerColumns(nodes: ViewNode[], deg: ReadonlyMap<string, number>): ColumnGroup[] {
  const groups: ColumnGroup[] = []
  for (const column of VIEW_COLUMNS) {
    const list = nodes
      .filter((n) => columnOf(n) === column)
      .sort(
        (a, b) =>
          Number(isStub(a)) - Number(isStub(b)) ||
          a.domain.localeCompare(b.domain) ||
          (deg.get(b.id) ?? 0) - (deg.get(a.id) ?? 0),
      )
    if (list.length) groups.push({ column, title: COLUMN_TITLE[column], nodeIds: list.map((n) => n.id) })
  }
  return groups
}

export const headerId = (c: ViewColumn) => `hdr:${c}`
export const domainBoxId = (d: string) => `dom:${d}`

/** Posições do modo Por camada (preset): colunas de até 16 nós; cabeçalho no topo. */
export function layerPositions(groups: ColumnGroup[]): Map<string, Point> {
  const pos = new Map<string, Point>()
  let x = 0
  for (const g of groups) {
    const sub = Math.ceil(g.nodeIds.length / PER_COL)
    g.nodeIds.forEach((id, i) => pos.set(id, { x: x + Math.floor(i / PER_COL) * COL_W, y: TOP + (i % PER_COL) * ROW_H }))
    pos.set(headerId(g.column), { x: x + ((sub - 1) * COL_W) / 2, y: 0 })
    x += sub * COL_W + COL_GAP
  }
  return pos
}

export type DomainGroup = { domain: string; nodeIds: string[] }

/** Caixas do modo Por domínio: ordem de `domains`, extras, e "sem-dominio" por último. */
export function domainGroups(nodes: ViewNode[], domains: string[]): DomainGroup[] {
  const order = [...domains.filter((d) => d !== NO_DOMAIN)]
  for (const n of nodes) if (n.domain !== NO_DOMAIN && !order.includes(n.domain)) order.push(n.domain)
  order.push(NO_DOMAIN)
  return order
    .map((domain) => ({ domain, nodeIds: nodes.filter((n) => n.domain === domain).map((n) => n.id) }))
    .filter((g) => g.nodeIds.length > 0)
}

export type ViewNodeData = {
  id: string
  label: string
  full: string
  c: ViewColumn
  size: number
  stub: 0 | 1
  parent?: string
}
export type ViewElementNode = {
  data: ViewNodeData | { id: string; label: string; isHdr?: true; isDomain?: true }
}
export type ViewElementEdge = { data: { id: string; source: string; target: string; rel: string; infra: boolean } }
export type ViewElements = {
  nodes: ViewElementNode[]
  edges: ViewElementEdge[]
  /** Só no modo camadas. */
  positions: Map<string, Point> | null
  columns: ColumnGroup[]
  domains: DomainGroup[]
}

export const nodeSize = (deg: number) => 18 + Math.min(26, deg * 2.2)

/** Elementos do Cytoscape para o modo, já filtrados. */
export function buildViewElements(data: ViewData, mode: ViewMode, f: ViewFilter): ViewElements {
  const { nodes, edges } = visibleView(data, f)
  const deg = viewDegrees(data.edges)
  const out: ViewElementNode[] = []
  const columns = mode === 'camadas' ? layerColumns(nodes, deg) : []
  const domains = mode === 'dominios' ? domainGroups(nodes, data.domains) : []
  for (const g of domains) out.push({ data: { id: domainBoxId(g.domain), label: g.domain, isDomain: true } })
  for (const n of nodes)
    out.push({
      data: {
        id: n.id,
        label: n.label,
        full: n.full,
        c: columnOf(n),
        size: nodeSize(deg.get(n.id) ?? 0),
        stub: isStub(n) ? 1 : 0,
        ...(mode === 'dominios' ? { parent: domainBoxId(n.domain) } : {}),
      },
    })
  for (const g of columns) out.push({ data: { id: headerId(g.column), label: g.title, isHdr: true } })
  return {
    nodes: out,
    edges: edges.map((e) => ({ data: { id: e.id, source: e.source, target: e.target, rel: e.rel, infra: e.infra } })),
    positions: mode === 'camadas' ? layerPositions(columns) : null,
    columns,
    domains,
  }
}

/** Busca que destaca: substring sem caixa em `label` ou `full`. Passe só os nós visíveis. */
export function viewSearch(nodes: ViewNode[], q: string): Set<string> {
  const t = q.trim().toLowerCase()
  if (!t) return new Set()
  return new Set(nodes.filter((n) => n.label.toLowerCase().includes(t) || n.full.toLowerCase().includes(t)).map((n) => n.id))
}

/** Serviços que usam a lib (só os que existem na view). */
export function libUsers(data: ViewData, libId: string | null): ViewNode[] {
  if (!libId) return []
  const lib = data.libs.find((l) => l.id === libId)
  if (!lib) return []
  const byId = new Map(data.nodes.map((n) => [n.id, n]))
  return lib.servicos.map((id) => byId.get(id)).filter((n): n is ViewNode => !!n)
}

/**
 * Vizinhos do nó no grafo desenhado: quem ele chama e quem o chama, só entre os nós e
 * arestas visíveis com os controles atuais (plataforma e legenda), como na tela.
 */
export function viewNeighbors(data: ViewData, id: string, f: ViewFilter): { calls: ViewNode[]; calledBy: ViewNode[] } {
  const { nodes, edges } = visibleView(data, f)
  const byId = new Map(nodes.map((n) => [n.id, n]))
  const uniq = (ids: string[]) => [...new Set(ids)].map((x) => byId.get(x)).filter((n): n is ViewNode => !!n)
  return {
    calls: uniq(edges.filter((e) => e.source === id).map((e) => e.target)),
    calledBy: uniq(edges.filter((e) => e.target === id).map((e) => e.source)),
  }
}

/** Nós em destaque: "Quem usa a lib" vence a busca; sem nenhum dos dois, nada em destaque. */
export function emphasisFor(libNodes: ViewNode[] | null, hl: string, hits: ReadonlySet<string>): Set<string> | null {
  if (libNodes) return new Set(libNodes.map((n) => n.id))
  if (hl.trim()) return new Set(hits)
  return null
}
