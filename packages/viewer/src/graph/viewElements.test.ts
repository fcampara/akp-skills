import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'
import { parseView } from '../data/view'
import type { ViewData } from '../types'
import {
  buildViewElements,
  domainBoxId,
  headerId,
  layerColumns,
  legendCounts,
  libUsers,
  STUB_KEY,
  viewDegrees,
  viewNeighbors,
  viewSearch,
  visibleView,
} from './viewElements'

const raw = JSON.parse(readFileSync(new URL('../data/fixtures/view.sample.json', import.meta.url), 'utf8'))
const parsed = parseView(raw)
if (parsed.status !== 'ok') throw new Error('fixture inválida')
const data: ViewData = parsed.data

describe('visibleView', () => {
  it('padrão esconde plataforma (nós hidden e arestas infra)', () => {
    const v = visibleView(data, { showPlatform: false })
    expect(v.nodes).toHaveLength(data.stats.visiveis_padrao)
    expect(v.nodes.some((n) => n.kind === 'plataforma')).toBe(false)
    expect(v.edges.some((e) => e.infra)).toBe(false)
  })
  it('"Mostrar plataforma" traz os nós hidden e as arestas infra', () => {
    const v = visibleView(data, { showPlatform: true })
    expect(v.nodes).toHaveLength(13)
    expect(v.edges.filter((e) => e.infra)).toHaveLength(3)
  })
  it('legenda desliga coluna e "sem análise"; arestas soltas saem', () => {
    const v = visibleView(data, { showPlatform: false, off: new Set(['banco', STUB_KEY]) })
    expect(v.nodes.find((n) => n.kind === 'banco')).toBeUndefined()
    expect(v.nodes.find((n) => n.id === 'ext:estoque-legado')).toBeUndefined()
    expect(v.edges.some((e) => e.target === 'db:compartilhado' || e.target === 'ext:estoque-legado')).toBe(false)
  })
  it('contagem da legenda por coluna + sem análise', () => {
    const c = legendCounts(data, false)
    expect(Object.fromEntries(c)).toEqual({
      frontend: 1,
      bff: 1,
      borda: 1,
      backend: 3,
      [STUB_KEY]: 1,
      ferramenta: 1,
      api: 1,
      banco: 1,
      topico: 1,
      terceiro: 1,
    })
    expect(legendCounts(data, true).get('plataforma')).toBe(2)
  })
})

describe('modo Por camada', () => {
  it('colunas na ordem do contrato, só as que têm nó; analisados antes de sem análise, domínio, grau desc', () => {
    const v = visibleView(data, { showPlatform: false })
    const cols = layerColumns(v.nodes, viewDegrees(data.edges))
    expect(cols.map((c) => c.column)).toEqual([
      'frontend',
      'borda',
      'bff',
      'backend',
      'ferramenta',
      'api',
      'banco',
      'topico',
      'terceiro',
    ])
    // pagamentos (dominio pagamentos) < pedidos-api (pedidos); estoque-legado (sem análise) por último
    expect(cols.find((c) => c.column === 'backend')!.nodeIds).toEqual([
      'svc:pagamentos',
      'svc:pedidos-api',
      'ext:estoque-legado',
    ])
  })
  it('posições preset: x por coluna (190 + 90 de vão), y = 70 + i*58, cabeçalho em y 0; plataforma só com o toggle', () => {
    const el = buildViewElements(data, 'camadas', { showPlatform: false })
    const pos = el.positions!
    expect(pos.get('svc:fe-loja')).toEqual({ x: 0, y: 70 })
    expect(pos.get(headerId('frontend'))).toEqual({ x: 0, y: 0 })
    expect(pos.get('svc:proxy-borda')).toEqual({ x: 280, y: 70 })
    expect(pos.get('ext:estoque-legado')).toEqual({ x: 840, y: 70 + 2 * 58 })
    expect(el.nodes.some((n) => n.data.id === headerId('plataforma'))).toBe(false)
    expect(el.nodes.some((n) => 'parent' in n.data)).toBe(false)
    const withPlat = buildViewElements(data, 'camadas', { showPlatform: true })
    expect(withPlat.columns.at(-1)!.column).toBe('plataforma')
    expect(withPlat.positions!.get('ext:consul')!.x).toBeGreaterThan(pos.get('ext:gateway-pagamento')!.x)
  })
  it('nó sem análise sai com stub=1; tamanho cresce com o grau', () => {
    const el = buildViewElements(data, 'camadas', { showPlatform: false })
    const d = (id: string) => el.nodes.find((n) => n.data.id === id)!.data as { stub: number; size: number; c: string }
    expect(d('ext:estoque-legado')).toMatchObject({ stub: 1, c: 'backend' })
    expect(d('svc:pedidos-api').stub).toBe(0)
    expect(d('svc:pedidos-api').size).toBeGreaterThan(d('svc:tools-deploy').size)
    expect(d('api:catalogo').c).toBe('api')
  })
})

describe('modo Por domínio', () => {
  it('uma caixa (compound) por domínio com nó + sem-dominio por último; sem cabeçalhos e sem posições', () => {
    const el = buildViewElements(data, 'dominios', { showPlatform: false })
    expect(el.domains.map((g) => g.domain)).toEqual(['loja', 'pagamentos', 'pedidos', 'sem-dominio'])
    expect(el.nodes.filter((n) => 'isDomain' in n.data).map((n) => n.data.id)).toEqual([
      domainBoxId('loja'),
      domainBoxId('pagamentos'),
      domainBoxId('pedidos'),
      domainBoxId('sem-dominio'),
    ])
    const fe = el.nodes.find((n) => n.data.id === 'svc:fe-loja')!.data as { parent?: string }
    expect(fe.parent).toBe('dom:loja')
    expect(el.nodes.some((n) => 'isHdr' in n.data)).toBe(false)
    expect(el.positions).toBeNull()
  })
})

describe('controles', () => {
  it('"Quem usa a lib X" devolve os serviços da lib', () => {
    expect(libUsers(data, 'lib:ui-kit').map((n) => n.id)).toEqual(['svc:bff-loja', 'svc:fe-loja'])
    expect(libUsers(data, 'lib:nao-existe')).toEqual([])
    expect(libUsers(data, null)).toEqual([])
  })
  it('busca destaca por label ou full, sem caixa', () => {
    expect([...viewSearch(data.nodes, 'LOJA')].sort()).toEqual(['svc:bff-loja', 'svc:fe-loja'])
    expect([...viewSearch(data.nodes, 'api de pedidos')]).toEqual(['svc:pedidos-api'])
    expect(viewSearch(data.nodes, '  ').size).toBe(0)
  })
  it('vizinhos: Chama / É chamado por, infra só com a plataforma ligada', () => {
    const n = viewNeighbors(data, 'svc:pedidos-api', false)
    expect(n.calls.map((x) => x.id)).toEqual(['db:compartilhado', 'topic:pedido-criado', 'ext:estoque-legado'])
    expect(n.calledBy.map((x) => x.id)).toEqual(['svc:bff-loja'])
    expect(viewNeighbors(data, 'svc:pedidos-api', true).calls.map((x) => x.id)).toContain('ext:consul')
  })
})
