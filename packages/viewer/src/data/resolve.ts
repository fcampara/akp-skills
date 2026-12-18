// Nó ↔ documento: resolve `[[id]]`, caminho do documento de um nó e o nó de um documento.
import type { GraphEdge, GraphNode } from '../types'
import { isMarkdownPath } from './docs'
import type { LintReport } from './freshness'
import { normalizePath } from './search'

export type Resolver = {
  nodesById: Map<string, GraphNode>
  /** Caminho por id (índice de busca), quando carregado. */
  pathById: Map<string, string> | null
  lint: LintReport | null
}

/** Nó pelo id exato ou, sem prefixo de tipo, pelo final `:<id>` (primeiro que bater). */
export function findNode(target: string, nodes: Iterable<GraphNode>, byId: Map<string, GraphNode>): GraphNode | null {
  const exact = byId.get(target)
  if (exact) return exact
  if (target.includes(':')) return null
  for (const n of nodes) if (n.id.endsWith(`:${target}`)) return n
  return null
}

function stem(p: string): string {
  return normalizePath(p).split('/').pop()!.replace(/\.md$/i, '')
}

/** Caminho do documento de um id: `source` .md do nó, índice de busca, ou o lint pelo nome do arquivo. */
export function docPathForId(id: string, r: Resolver): string | null {
  const node = r.nodesById.get(id)
  if (node && isMarkdownPath(node.source)) return normalizePath(node.source)
  const fromIndex = r.pathById?.get(id)
  if (fromIndex) return fromIndex
  if (r.lint) {
    const [prefix, ...rest] = id.split(':')
    const slug = rest.length ? rest.join(':') : prefix
    const wantAnalysis = rest.length > 0 && prefix === 'analysis'
    for (const [key, entry] of Object.entries(r.lint.docs)) {
      if (stem(key) !== slug) continue
      if (!rest.length || !wantAnalysis || entry.kind === 'analysis') return normalizePath(key)
    }
  }
  return null
}

/** Ids de quem documenta o nó (arestas `documents`). */
export function documentedBy(nodeId: string, edges: GraphEdge[]): string[] {
  return [...new Set(edges.filter((e) => e.type === 'documents' && e.to === nodeId).map((e) => e.from))]
}

/** Nó descrito por um documento: id do frontmatter, `source` igual ou o índice. */
export function nodeForDoc(
  path: string,
  fmId: string | null,
  r: Resolver,
  nodes: Iterable<GraphNode>,
): GraphNode | null {
  if (fmId) {
    const n = r.nodesById.get(fmId)
    if (n) return n
  }
  const want = normalizePath(path)
  for (const n of nodes) if (isMarkdownPath(n.source) && normalizePath(n.source) === want) return n
  if (r.pathById) for (const [id, p] of r.pathById) if (p === want && r.nodesById.has(id)) return r.nodesById.get(id)!
  return null
}
