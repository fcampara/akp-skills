import { existsSync, readFileSync, realpathSync } from 'node:fs'
import { join, sep } from 'node:path'

export type KnowledgeResponse = {
  status: number
  body: string
  contentType: string
}

const GRAPH_FILES = new Set([
  'nodes.json',
  'edges.json',
  'metadata.json',
  'search-index.json',
  'lint.json',
  'view.json',
])

function fail(status: number, body: string): KnowledgeResponse {
  return { status, body, contentType: 'text/plain; charset=utf-8' }
}

function inside(rootReal: string, candidate: string): boolean {
  const prefix = rootReal.endsWith(sep) ? rootReal : rootReal + sep
  return candidate === rootReal || candidate.startsWith(prefix)
}

export function handleKnowledgeRequest(
  contextRoot: string,
  urlPathAndQuery: string,
): KnowledgeResponse {
  const rootReal = realpathSync(contextRoot)
  const url = new URL(urlPathAndQuery, 'http://viewer.local')
  const pathname = decodeURIComponent(url.pathname)

  if (pathname.startsWith('/graph/')) {
    const name = pathname.slice('/graph/'.length)
    if (!GRAPH_FILES.has(name) || name.includes('..') || name.includes('/') || name.includes('\\')) {
      return fail(404, 'not found')
    }
    const abs = join(rootReal, 'graph', name)
    if (!existsSync(abs)) return fail(404, 'not found')
    const real = realpathSync(abs)
    if (!inside(rootReal, real)) return fail(400, 'bad path')
    return {
      status: 200,
      body: readFileSync(real, 'utf8'),
      contentType: 'application/json; charset=utf-8',
    }
  }

  if (pathname === '/doc') {
    const source = url.searchParams.get('source') || ''
    const norm = source.replace(/\\/g, '/')
    if (!norm || norm.includes('..') || !norm.startsWith('docs/') || !norm.endsWith('.md')) {
      return fail(norm.includes('..') ? 400 : 404, 'bad source')
    }
    const abs = join(rootReal, ...norm.split('/'))
    if (!existsSync(abs)) return fail(404, 'not found')
    const real = realpathSync(abs)
    if (!inside(rootReal, real)) return fail(400, 'bad path')
    return {
      status: 200,
      body: readFileSync(real, 'utf8'),
      contentType: 'text/markdown; charset=utf-8',
    }
  }

  return fail(404, 'not found')
}
