// Documento do corpus: carregar, separar frontmatter, títulos, links e resumo (puro, sem React).
import { parse as parseYaml } from 'yaml'
import { defaultUrlTransform } from 'react-markdown'
import { markdownUrl } from './markdown'
import { normalizePath, normalizeText } from './search'
import type { GraphNode } from '../types'

export type Frontmatter = Record<string, unknown>
export type ParsedDoc = { frontmatter: Frontmatter; body: string; frontmatterError: boolean }
export type Heading = { depth: number; text: string; slug: string }

const FM = /^\uFEFF?---\r?\n([\s\S]*?)\r?\n---[ \t]*(?:\r?\n|$)/

export function splitFrontmatter(raw: string): ParsedDoc {
  const m = FM.exec(raw)
  if (!m) return { frontmatter: {}, body: raw, frontmatterError: false }
  const body = raw.slice(m[0].length)
  try {
    const data = parseYaml(m[1]) as unknown
    const fm = data && typeof data === 'object' && !Array.isArray(data) ? (data as Frontmatter) : {}
    return { frontmatter: fm, body, frontmatterError: false }
  } catch {
    return { frontmatter: {}, body, frontmatterError: true }
  }
}

/** Slug de título (minúsculas, sem acento, só letras, números e hífen). */
export function slugify(text: string): string {
  return (
    normalizeText(text)
      .replace(/[^\p{L}\p{N}\s-]/gu, '')
      .trim()
      .replace(/\s+/g, '-') || 'secao'
  )
}

/** Gera slugs únicos na ordem em que aparecem (mesma regra para o sumário e para o HTML). */
export function makeSlugger(): (text: string) => string {
  const seen = new Map<string, number>()
  return (text) => {
    const base = slugify(text)
    const n = seen.get(base) ?? 0
    seen.set(base, n + 1)
    return n ? `${base}-${n}` : base
  }
}

/** Texto do título sem a marcação inline mais comum. */
export function headingText(md: string): string {
  return md
    .replace(/!?\[([^\]]*)\]\([^)]*\)/g, '$1')
    .replace(/\[\[(?:[a-z_]+:)?([^\]|]+)(?:\|([^\]]+))?\]\]/g, (_m, id, label) => label ?? id)
    .replace(/[`*_~]/g, '')
    .replace(/\s+#+\s*$/, '')
    .trim()
}

/** Percorre as linhas fora de blocos de código (``` ou ~~~). */
function eachProseLine(body: string, fn: (line: string, index: number) => string | void): string[] {
  const lines = body.split(/\r?\n/)
  let fence: string | null = null
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i]
    const f = /^\s{0,3}(`{3,}|~{3,})/.exec(line)
    if (f) {
      if (!fence) fence = f[1][0].repeat(f[1].length)
      else if (line.trim().startsWith(fence)) fence = null
      continue
    }
    if (fence) continue
    const out = fn(line, i)
    if (typeof out === 'string') lines[i] = out
  }
  return lines
}

export function extractHeadings(body: string): Heading[] {
  const slug = makeSlugger()
  const out: Heading[] = []
  eachProseLine(body, (line) => {
    const m = /^\s{0,3}(#{1,6})\s+(.+?)\s*$/.exec(line)
    if (!m) return
    const text = headingText(m[2])
    if (text) out.push({ depth: m[1].length, text, slug: slug(text) })
  })
  return out
}

export const NODE_LINK = 'akp:node/'
const WIKILINK = /\[\[([a-z_]+:)?([A-Za-z0-9][\w.-]*)(?:\|([^\]\n]+))?\]\]/g

/** Troca `[[id]]`/`[[tipo:id]]`/`[[id|rótulo]]` por links `akp:node/…`, fora de código. */
export function rewriteWikilinks(body: string): string {
  return eachProseLine(body, (line) => {
    if (!line.includes('[[')) return
    // Não mexe dentro de `código inline`.
    return line
      .split(/(`+[^`]*`+)/)
      .map((part) =>
        part.startsWith('`')
          ? part
          : part.replace(WIKILINK, (_m, prefix: string | undefined, id: string, label: string | undefined) => {
              const target = `${prefix ?? ''}${id}`
              return `[${(label ?? id).replace(/[[\]]/g, '')}](${NODE_LINK}${encodeURIComponent(target)})`
            }),
      )
      .join('')
  }).join('\n')
}

/** Resolve `../x.md#sec` a partir do caminho do documento atual. `null` se sair da raiz. */
export function resolveRelative(fromDoc: string, href: string): { path: string; hash: string } | null {
  const [rawPath, ...rest] = href.split('#')
  const hash = rest.join('#')
  let decoded = rawPath
  try {
    decoded = decodeURIComponent(rawPath)
  } catch {
    /* mantém */
  }
  const base = normalizePath(fromDoc).split('/').slice(0, -1)
  const parts = decoded.startsWith('/') ? [] : base
  for (const seg of decoded.replace(/\\/g, '/').split('/')) {
    if (!seg || seg === '.') continue
    if (seg === '..') {
      if (!parts.length) return null
      parts.pop()
    } else parts.push(seg)
  }
  return { path: parts.join('/'), hash }
}

export type LinkKind =
  | { kind: 'node'; target: string }
  | { kind: 'anchor'; slug: string }
  | { kind: 'doc'; path: string; hash: string }
  | { kind: 'external'; href: string }
  | { kind: 'none' }

export function classifyLink(href: string | undefined, fromDoc: string): LinkKind {
  if (!href) return { kind: 'none' }
  if (href.startsWith(NODE_LINK)) return { kind: 'node', target: decodeURIComponent(href.slice(NODE_LINK.length)) }
  if (href.startsWith('#')) return { kind: 'anchor', slug: decodeURIComponent(href.slice(1)) }
  if (/^(https?:|mailto:)/i.test(href)) return { kind: 'external', href }
  if (/^[a-z][a-z0-9+.-]*:/i.test(href)) return { kind: 'none' }
  const rel = resolveRelative(fromDoc, href)
  return rel ? { kind: 'doc', ...rel } : { kind: 'none' }
}

/** Mantém `akp:` e caminhos relativos; o resto passa pela regra segura do react-markdown. */
export function safeUrlTransform(url: string): string {
  if (url.startsWith(NODE_LINK)) return url
  return defaultUrlTransform(url)
}

/** Primeiros parágrafos de texto corrido (sem títulos, tabelas, listas e código). */
export function summarize(body: string, maxChars = 600, maxParagraphs = 2): string {
  const paras: string[] = []
  let current: string[] = []
  const flush = () => {
    if (current.length) paras.push(current.join(' '))
    current = []
  }
  const lines = rewriteWikilinks(body).split(/\r?\n/)
  let fence = false
  for (const line of lines) {
    if (/^\s{0,3}(`{3,}|~{3,})/.test(line)) {
      fence = !fence
      flush()
      continue
    }
    if (fence) continue
    const t = line.trim()
    if (!t || /^(#|\||>|[-*+]\s|\d+[.)]\s|<|---|\*\*\*|!\[)/.test(t)) {
      flush()
      if (paras.length >= maxParagraphs) break
      continue
    }
    current.push(t)
  }
  flush()
  let out = ''
  for (const p of paras.slice(0, maxParagraphs)) {
    if (out.length + p.length > maxChars) {
      if (!out) out = `${p.slice(0, maxChars).replace(/\s+\S*$/, '')}…`
      break
    }
    out = out ? `${out}\n\n${p}` : p
  }
  return out
}

export function isMarkdownPath(p: string | null | undefined): p is string {
  return !!p && /\.md$/i.test(p)
}

/**
 * Caminho do documento de um nó: `source` quando é `.md`; senão o caminho do mesmo `id`
 * no índice de busca (frontmatter), quando já carregado.
 */
export function docPathFor(
  node: Pick<GraphNode, 'id' | 'source'> | undefined | null,
  pathById?: Map<string, string> | null,
): string | null {
  if (!node) return null
  if (isMarkdownPath(node.source)) return normalizePath(node.source)
  return pathById?.get(node.id) ?? null
}

/** Valores do frontmatter que viram texto curto no cabeçalho. */
export function fmText(fm: Frontmatter, key: string): string | null {
  const v = fm[key]
  if (v == null || v === '') return null
  if (Array.isArray(v)) return v.map(String).join(', ')
  if (typeof v === 'object') return null
  return String(v)
}

export type DocLoad = { text: string; ms: number } | { error: 'not_found' | 'failed'; ms: number }

const docCache = new Map<string, Promise<DocLoad>>()

/** Busca o `.md` no servidor do viewer (com cache). */
export function fetchDocument(path: string, fetcher: typeof fetch = fetch): Promise<DocLoad> {
  const key = normalizePath(path)
  let p = docCache.get(key)
  if (!p) {
    const t0 = performance.now()
    p = fetcher(markdownUrl(key))
      .then(async (res): Promise<DocLoad> => {
        if (res.status === 404 || res.status === 400) return { error: 'not_found', ms: performance.now() - t0 }
        if (!res.ok) return { error: 'failed', ms: performance.now() - t0 }
        return { text: await res.text(), ms: performance.now() - t0 }
      })
      .catch((): DocLoad => ({ error: 'failed', ms: performance.now() - t0 }))
    p.then((r) => {
      if ('error' in r && r.error === 'failed') docCache.delete(key)
    })
    docCache.set(key, p)
  }
  return p
}
