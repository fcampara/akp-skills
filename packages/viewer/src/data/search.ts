// Pesquisa em todo o corpus, no navegador, sobre graph/search-index.json (gerado pelo AKP).
import MiniSearch, { type SearchResult } from 'minisearch'

export const SEARCH_INDEX_URL = '/knowledge/graph/search-index.json'
export const SEARCH_INDEX_COMMAND =
  'python skills/akp-knowledge/scripts/build_search_index.py --context <raiz>'

export type SearchChunk = {
  id: string
  type: string
  domain: string | null
  label: string
  path: string
  section: string | null
  text: string
  search_text: string
  chunk_id: string
}

export type SearchHit = {
  chunkId: string
  nodeId: string
  type: string
  domain: string | null
  label: string
  path: string
  section: string | null
  text: string
  score: number
  terms: string[]
}

export type SearchFilters = { tipo?: string; dominio?: string }

export type CorpusSearch = {
  chunks: number
  docs: number
  types: string[]
  domains: string[]
  /** Caminho do documento por id de nó (frontmatter `id`). */
  pathById: Map<string, string>
  buildMs: number
  search: (query: string, filters?: SearchFilters, limit?: number) => SearchHit[]
}

/** Minúsculas e sem acento (mesma regra do `search_text` do índice). */
export function normalizeText(value: string): string {
  return value.normalize('NFKD').replace(/[\u0300-\u036f]/g, '').toLowerCase()
}

/** `docs\a\b.md` → `docs/a/b.md`. */
export function normalizePath(p: string): string {
  return p.replace(/\\/g, '/').replace(/^\.\//, '')
}

export function buildCorpusSearch(raw: { chunks?: SearchChunk[] }): CorpusSearch {
  const t0 = performance.now()
  const chunks = (raw.chunks ?? []).map((c) => ({ ...c, node_id: c.id, path: normalizePath(c.path) }))
  const mini = new MiniSearch<SearchChunk & { node_id: string }>({
    idField: 'chunk_id',
    fields: ['label', 'section', 'search_text'],
    storeFields: ['node_id', 'type', 'domain', 'label', 'path', 'section', 'text'],
    processTerm: (term) => normalizeText(term),
    searchOptions: {
      boost: { label: 4, section: 1.5 },
      prefix: true,
      fuzzy: (term) => (term.length > 4 ? 0.2 : false),
      combineWith: 'AND',
    },
  })
  // chunk_id repetido derrubaria o addAll; o primeiro vence.
  const seen = new Set<string>()
  const unique = chunks.filter((c) => !seen.has(c.chunk_id) && seen.add(c.chunk_id))
  mini.addAll(unique)

  const pathById = new Map<string, string>()
  for (const c of unique) if (c.id && !pathById.has(c.id)) pathById.set(c.id, c.path)
  const types = [...new Set(unique.map((c) => c.type).filter(Boolean))].sort()
  const domains = [...new Set(unique.map((c) => c.domain).filter((d): d is string => !!d))].sort()
  const docs = new Set(unique.map((c) => c.path)).size

  const search = (query: string, filters: SearchFilters = {}, limit = 20): SearchHit[] => {
    const q = query.trim()
    if (!q) return []
    const filter = (r: SearchResult) =>
      (!filters.tipo || r.type === filters.tipo) && (!filters.dominio || r.domain === filters.dominio)
    let results = mini.search(q, { filter })
    if (!results.length && q.includes(' ')) results = mini.search(q, { filter, combineWith: 'OR' })
    // Um resultado por documento: o trecho de maior pontuação.
    const byDoc = new Map<string, SearchHit>()
    for (const r of results) {
      const key = String(r.path)
      if (byDoc.has(key)) continue
      byDoc.set(key, {
        chunkId: String(r.id),
        nodeId: String(r.node_id ?? ''),
        type: String(r.type ?? ''),
        domain: (r.domain as string | null) ?? null,
        label: String(r.label ?? ''),
        path: key,
        section: (r.section as string | null) ?? null,
        text: String(r.text ?? ''),
        score: r.score,
        terms: r.terms,
      })
      if (byDoc.size >= limit) break
    }
    return [...byDoc.values()]
  }

  return { chunks: unique.length, docs, types, domains, pathById, buildMs: performance.now() - t0, search }
}

export type SnippetPart = { text: string; hit: boolean }

/**
 * Trecho em volta do primeiro termo encontrado, com os termos marcados.
 * Compara sem acento; o texto devolvido mantém a grafia original.
 */
export function snippet(text: string, terms: string[], radius = 90): SnippetPart[] {
  const plain = text.replace(/\s+/g, ' ').trim()
  const norm = normalizeText(plain)
  const wanted = [...new Set(terms.map(normalizeText).filter((t) => t.length > 1))]
  let first = -1
  for (const t of wanted) {
    const i = norm.indexOf(t)
    if (i >= 0 && (first < 0 || i < first)) first = i
  }
  const start = first < 0 ? 0 : Math.max(0, first - radius)
  const end = Math.min(plain.length, (first < 0 ? 0 : first) + radius * 2)
  const window = plain.slice(start, end)
  const normWin = norm.slice(start, end)
  const parts: SnippetPart[] = []
  if (start > 0) parts.push({ text: '…', hit: false })
  let pos = 0
  while (pos < window.length) {
    let best = -1
    let bestLen = 0
    for (const t of wanted) {
      const i = normWin.indexOf(t, pos)
      if (i >= 0 && (best < 0 || i < best || (i === best && t.length > bestLen))) {
        best = i
        bestLen = t.length
      }
    }
    if (best < 0) {
      parts.push({ text: window.slice(pos), hit: false })
      break
    }
    if (best > pos) parts.push({ text: window.slice(pos, best), hit: false })
    parts.push({ text: window.slice(best, best + bestLen), hit: true })
    pos = best + bestLen
  }
  if (end < plain.length) parts.push({ text: '…', hit: false })
  return parts
}

export type SearchLoad = { search: CorpusSearch; fetchMs: number; totalMs: number }

let cached: Promise<SearchLoad | null> | null = null

/** Carrega o índice uma vez (na primeira pesquisa). `null` quando o arquivo não existe. */
export function loadCorpusSearch(fetcher: typeof fetch = fetch): Promise<SearchLoad | null> {
  if (!cached) {
    cached = (async () => {
      const t0 = performance.now()
      const res = await fetcher(SEARCH_INDEX_URL)
      if (!res.ok) return null
      const raw = (await res.json()) as { chunks?: SearchChunk[] }
      const fetchMs = performance.now() - t0
      const search = buildCorpusSearch(raw)
      return { search, fetchMs, totalMs: performance.now() - t0 }
    })().catch((err) => {
      cached = null
      throw err
    })
  }
  return cached
}

export function resetCorpusSearchCache(): void {
  cached = null
}
