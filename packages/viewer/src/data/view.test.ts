import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'
import { loadView, parseView, VIEW_URL } from './view'

const sample = JSON.parse(readFileSync(new URL('./fixtures/view.sample.json', import.meta.url), 'utf8'))

const fetcher = (status: number, body: unknown) =>
  (async (url: string) => {
    fetcher.calls.push(url)
    return new Response(typeof body === 'string' ? body : JSON.stringify(body), { status })
  }) as unknown as typeof fetch
fetcher.calls = [] as string[]

describe('loadView (graph/view.json)', () => {
  it('lê a fixture do contrato v1 e mantém nós, arestas, libs e stats', async () => {
    const r = await loadView(fetcher(200, sample))
    expect(fetcher.calls.at(-1)).toBe(VIEW_URL)
    expect(VIEW_URL).toBe('/knowledge/graph/view.json')
    if (r.status !== 'ok') throw new Error(r.status)
    expect(r.data.nodes).toHaveLength(13)
    expect(r.data.edges).toHaveLength(14)
    expect(r.data.libs.map((l) => l.id)).toEqual(['lib:http-client', 'lib:ui-kit'])
    expect(r.data.stats).toMatchObject({ antes: 21, depois: 13, visiveis_padrao: 11 })
    const stub = r.data.nodes.find((n) => n.id === 'ext:estoque-legado')!
    expect(stub).toMatchObject({ kind: 'service', camada: 'backend', status: 'sem análise', classe: 'interno' })
    const plat = r.data.nodes.filter((n) => n.hidden).map((n) => n.kind)
    expect(plat).toEqual(['plataforma', 'plataforma'])
    expect(r.data.edges.filter((e) => e.infra)).toHaveLength(3)
  })

  it('404 → missing (a visão geral mostra o comando build_graph.py)', async () => {
    expect(await loadView(fetcher(404, 'not found'))).toEqual({ status: 'missing' })
  })

  it('JSON quebrado, erro HTTP ou rede → invalid', async () => {
    expect((await loadView(fetcher(200, '{oops'))).status).toBe('invalid')
    expect((await loadView(fetcher(500, 'x'))).status).toBe('invalid')
    const down = (async () => {
      throw new Error('offline')
    }) as unknown as typeof fetch
    expect(await loadView(down)).toEqual({ status: 'invalid', reason: 'falha de rede' })
  })

  it('recusa schema_version diferente de 1', () => {
    expect(parseView({ ...sample, schema_version: 2 }).status).toBe('invalid')
    expect(parseView([]).status).toBe('invalid')
  })

  it('normaliza: aresta para nó ausente ou laço sai; meta vazia e ficha sem itens somem; "sem-dominio" fora de domains', () => {
    const r = parseView({
      schema_version: 1,
      nodes: [
        { id: 'svc:a', label: 'a', kind: 'service', camada: 'backend', domain: '', meta: { Repo: 'a', Stack: '' }, ficha: { Libs: [], Banco: ['x'] } },
        { id: 'svc:b', kind: 'service', camada: 'frontend', domain: 'd1' },
      ],
      edges: [
        { id: 'e1', source: 'svc:a', target: 'svc:b', rel: 'uses' },
        { id: 'e2', source: 'svc:a', target: 'svc:zz', rel: 'uses' },
        { id: 'e3', source: 'svc:a', target: 'svc:a', rel: 'uses' },
      ],
      domains: ['d1', 'sem-dominio'],
    })
    if (r.status !== 'ok') throw new Error(r.status)
    expect(r.data.edges.map((e) => e.id)).toEqual(['e1'])
    expect(r.data.nodes[0]).toMatchObject({ domain: 'sem-dominio', meta: { Repo: 'a' }, ficha: { Banco: ['x'] }, full: 'a' })
    expect(r.data.nodes[1]).toMatchObject({ label: 'svc:b', hidden: false, source: '' })
    expect(r.data.domains).toEqual(['d1'])
    expect(r.data.libs).toEqual([])
  })
})
