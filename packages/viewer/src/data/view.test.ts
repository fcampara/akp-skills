import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'
import {
  loadView,
  MAX_CONCEITOS_POR_DOMINIO,
  MAX_DOMINIOS,
  MAX_SERVICOS_POR_DOMINIO,
  parseDominios,
  parseView,
  VIEW_URL,
} from './view'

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

  it('fixture: produto por serviço (null quando não há) e bloco dominios ordenado', async () => {
    const r = parseView(sample)
    if (r.status !== 'ok') throw new Error(r.status)
    const by = new Map(r.data.nodes.map((n) => [n.id, n]))
    expect(by.get('svc:fe-loja')!.produto).toEqual({
      source: 'docs/produto/fe-loja.md',
      validacao: 'inferido',
      regras: 4,
      confirmadas: 0,
      duvidas: 2,
      divergencias: 0,
    })
    expect(by.get('svc:pedidos-api')!.produto).toMatchObject({ validacao: 'parcial', confirmadas: 2, divergencias: 1 })
    expect(by.get('svc:pagamentos')!.produto).toBeNull()
    expect(by.get('api:catalogo')!.produto).toBeNull()
    expect(r.data.dominios!.map((d) => d.id)).toEqual(['loja', 'pagamentos', 'pedidos'])
    expect(r.data.dominios![0]).toMatchObject({ readme: 'docs/domains/loja/README.md', conceitos: ['concept:carrinho'] })
    expect(r.data.dominios![0].servicos).toEqual([
      { slug: 'bff-loja', produto: false, validacao: null, regras: 0, confirmadas: 0, duvidas: 0 },
      { slug: 'fe-loja', produto: true, validacao: 'inferido', regras: 4, confirmadas: 0, duvidas: 2 },
    ])
    // `domains` (modo "Por domínio") fica como estava.
    expect(r.data.domains).toEqual(['loja', 'pagamentos', 'pedidos'])
  })

  it('view.json sem os campos novos: produto null e dominios [] (schema_version continua 1)', () => {
    const { dominios: _d, ...semDominios } = sample
    const nodes = sample.nodes.map(({ produto: _p, ...n }: Record<string, unknown>) => n)
    const r = parseView({ ...semDominios, nodes })
    if (r.status !== 'ok') throw new Error(r.status)
    expect(r.data.nodes.every((n) => n.produto === null)).toBe(true)
    expect(r.data.dominios).toEqual([])
    expect(r.data.schema_version).toBe(1)
  })

  it('produto inválido vira null; contagens e estado inválidos são normalizados', () => {
    const r = parseView({
      schema_version: 1,
      nodes: [
        { id: 'svc:a', produto: { source: 'docs/produto/a.txt' } },
        { id: 'svc:b', produto: 'docs/produto/b.md' },
        { id: 'svc:c', produto: { source: 'docs/produto/c.md', validacao: 'talvez', regras: -2, confirmadas: '3', duvidas: 2.7, divergencias: Infinity } },
      ],
      edges: [],
    })
    if (r.status !== 'ok') throw new Error(r.status)
    expect(r.data.nodes.map((n) => n.produto && n.produto.source)).toEqual([null, null, 'docs/produto/c.md'])
    expect(r.data.nodes[2].produto).toMatchObject({ validacao: 'inferido', regras: 0, confirmadas: 0, duvidas: 2, divergencias: 0 })
  })

  it('dominios: entradas sem id saem, readme sem .md vira null, serviço sem produto tem validacao null', () => {
    const d = parseDominios([
      { id: 'z', readme: 'docs/domains/z/README.txt', conceitos: ['a', 3, ''], servicos: [{ slug: 's', produto: false, validacao: 'validado' }, { produto: true }] },
      { readme: 'x.md' },
      'lixo',
      { id: 'a', servicos: [{ slug: 't', produto: true, validacao: 'nada', regras: 3 }] },
    ])
    expect(d.map((x) => x.id)).toEqual(['a', 'z'])
    expect(d[1]).toEqual({
      id: 'z',
      readme: null,
      conceitos: ['a'],
      servicos: [{ slug: 's', produto: false, validacao: null, regras: 0, confirmadas: 0, duvidas: 0 }],
    })
    expect(d[0].servicos[0]).toMatchObject({ produto: true, validacao: 'inferido', regras: 3 })
    expect(parseDominios({})).toEqual([])
  })

  it('tetos do bloco dominios: domínios, serviços e conceitos', () => {
    const muitos = Array.from({ length: MAX_DOMINIOS + 3 }, (_, i) => ({ id: `d${String(i).padStart(4, '0')}` }))
    expect(parseDominios(muitos)).toHaveLength(MAX_DOMINIOS)
    const [um] = parseDominios([
      {
        id: 'x',
        conceitos: Array.from({ length: MAX_CONCEITOS_POR_DOMINIO + 3 }, (_, i) => `c${i}`),
        servicos: Array.from({ length: MAX_SERVICOS_POR_DOMINIO + 3 }, (_, i) => ({ slug: `s${i}` })),
      },
    ])
    expect(um.conceitos).toHaveLength(MAX_CONCEITOS_POR_DOMINIO)
    expect(um.servicos).toHaveLength(MAX_SERVICOS_POR_DOMINIO)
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
