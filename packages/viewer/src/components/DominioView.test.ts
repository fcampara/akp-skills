import { readFileSync } from 'node:fs'
import { createElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import {
  MAX_CONCEITOS_POR_DOMINIO,
  MAX_DOMINIOS,
  MAX_SERVICOS_POR_DOMINIO,
  parseView,
  type ViewLoad,
} from '../data/view'
import type { ViewData, ViewDominio } from '../types'
import { capDominios, DominioView } from './DominioView'

const raw = JSON.parse(readFileSync(new URL('../data/fixtures/view.sample.json', import.meta.url), 'utf8'))

const ok = (r: ViewLoad): ViewData => {
  if (r.status !== 'ok') throw new Error(`fixture ${r.status}`)
  return r.data
}
const fixture = ok(parseView(raw))
const noop = () => {}

const render = (view: ViewLoad | null, dominio: string | null = null) =>
  renderToStaticMarkup(
    createElement(DominioView, {
      view,
      dominio,
      labelOf: (id: string) => `rótulo de ${id}`,
      resolveNode: () => null,
      onOpenNode: noop,
      onOpenDoc: noop,
      onDominio: noop,
      onServico: noop,
    }),
  )

const comDominios = (dominios: ViewDominio[] | undefined): ViewLoad => ({
  status: 'ok',
  data: { ...fixture, dominios },
})

const count = (html: string, re: RegExp) => (html.match(re) ?? []).length

describe('DominioView: lista de domínios', () => {
  it('lista os domínios do view.json na ordem do bloco, com contagens', () => {
    const html = render({ status: 'ok', data: fixture })
    expect(html).toContain('<h2 id="dominios-title">Domínios</h2>')
    const ids = [...html.matchAll(/class="dominio-item"><strong>([^<]+)<\/strong>/g)].map((m) => m[1])
    expect(ids).toEqual(['loja', 'pagamentos', 'pedidos'])
    expect(html).toContain('2 serviços · 1 com aba Produto · com regras do domínio')
    expect(html).toContain('1 serviço · 0 com aba Produto · sem regras do domínio')
    expect(html).not.toContain('role="alert"')
  })

  it('lista vazia (sem bloco `dominios` ou bloco vazio) mostra o que rodar, sem quebrar', () => {
    for (const d of [undefined, []]) {
      const html = render(comDominios(d))
      expect(html).toContain('não tem domínios')
      expect(html).toContain('build_graph.py --context &lt;raiz&gt;')
      expect(html).not.toContain('dominio-item')
    }
  })

  it('view.json carregando, ausente ou inválido', () => {
    expect(render(null)).toContain('Carregando domínios…')
    expect(render({ status: 'missing' })).toContain('Sem <code>graph/view.json</code>')
    expect(render({ status: 'invalid', reason: 'schema_version 9' })).toContain('inválido (schema_version 9)')
  })

  it('domínio da URL que não existe: aviso e a lista inteira', () => {
    const html = render({ status: 'ok', data: fixture }, 'nao-existe')
    expect(html).toContain('O domínio <code>nao-existe</code> não está no <code>view.json</code>')
    expect(html).toContain('role="alert"')
    expect(count(html, /class="dominio-item"/g)).toBe(3)
    expect(html).not.toContain('dominio-title')
  })
})

describe('DominioView: um domínio', () => {
  it('domínio com README: carrega as regras do domínio (o texto chega pelo /doc)', () => {
    const html = render({ status: 'ok', data: fixture }, 'loja')
    expect(html).toContain('<h2 id="dominio-title">Domínio loja</h2>')
    expect(html).toContain('Carregando regras do domínio…')
    expect(html).not.toContain('Sem regras de domínio escritas')
    expect(html).toContain('← Todos os domínios')
  })

  it('domínio sem README: "Sem regras de domínio escritas" e o domínio continua na tela', () => {
    const html = render({ status: 'ok', data: fixture }, 'pedidos')
    expect(html).toContain('Domínio pedidos')
    expect(html).toContain('Sem regras de domínio escritas.')
    expect(html).toContain('<code>docs/domains/pedidos/README.md</code>')
    expect(html).toContain('pedidos-api')
  })

  it('serviço sem produto: "Sem aba Produto" e contagens vazias; com produto: selo textual do estado', () => {
    const loja = render({ status: 'ok', data: fixture }, 'loja')
    const linhas = loja.split('<tr>').slice(2)
    expect(linhas[0]).toContain('bff-loja')
    expect(linhas[0]).toContain('<span class="seal seal-neutro">Sem aba Produto</span>')
    expect(linhas[0]).toContain('<td>—</td>')
    expect(linhas[1]).toContain('fe-loja')
    expect(linhas[1]).toContain('<span class="seal seal-revisar">⚠ Inferido</span>')
    expect(linhas[1]).toContain('<td>4</td><td>0</td><td>2</td>')

    const pedidos = render({ status: 'ok', data: fixture }, 'pedidos')
    expect(pedidos).toContain('⚠ Parcial')
    expect(pedidos).toContain('<td>5</td><td>2</td><td>1</td>')
  })

  it('selo Validado e produto:true sem estado caem em texto, sem cor nova', () => {
    const d: ViewDominio = {
      id: 'x',
      readme: null,
      conceitos: [],
      servicos: [
        { slug: 'a', produto: true, validacao: 'validado', regras: 1, confirmadas: 1, duvidas: 0 },
        { slug: 'b', produto: true, validacao: null, regras: 0, confirmadas: 0, duvidas: 0 },
      ],
    }
    const html = render(comDominios([d]), 'x')
    expect(html).toContain('<span class="seal seal-ok">✓ Validado</span>')
    expect(count(html, /Sem aba Produto/g)).toBe(1)
    const classes = new Set([...html.matchAll(/class="seal ([^"]+)"/g)].map((m) => m[1]))
    expect([...classes].every((c) => ['seal-ok', 'seal-revisar', 'seal-neutro'].includes(c))).toBe(true)
  })

  it('conceitos aparecem pelo rótulo do grafo', () => {
    const html = render({ status: 'ok', data: fixture }, 'loja')
    expect(html).toContain('Conceitos (1)')
    expect(html).toContain('rótulo de concept:carrinho')
    expect(render({ status: 'ok', data: fixture }, 'pedidos')).toContain('Nenhum conceito neste domínio.')
  })
})

describe('DominioView: tetos de entrada', () => {
  const svc = (i: number) => ({
    slug: `s${i}`,
    produto: false,
    validacao: null,
    regras: 0,
    confirmadas: 0,
    duvidas: 0,
  })

  it('o parser corta domínios, serviços e conceitos no teto', () => {
    const muitos = Array.from({ length: MAX_DOMINIOS + 5 }, (_, i) => ({
      id: `d${String(i).padStart(4, '0')}`,
      readme: null,
      conceitos: [],
      servicos: [],
    }))
    const r = ok(parseView({ ...raw, dominios: muitos }))
    expect(r.dominios).toHaveLength(MAX_DOMINIOS)
    const html = render({ status: 'ok', data: r })
    expect(count(html, /class="dominio-item"/g)).toBe(MAX_DOMINIOS)

    const grande = {
      id: 'g',
      readme: null,
      conceitos: Array.from({ length: MAX_CONCEITOS_POR_DOMINIO + 5 }, (_, i) => `concept:c${i}`),
      servicos: Array.from({ length: MAX_SERVICOS_POR_DOMINIO + 5 }, (_, i) => svc(i)),
    }
    const g = ok(parseView({ ...raw, dominios: [grande] })).dominios![0]
    expect(g.servicos).toHaveLength(MAX_SERVICOS_POR_DOMINIO)
    expect(g.conceitos).toHaveLength(MAX_CONCEITOS_POR_DOMINIO)
  })

  it('o leitor também corta quando recebe dados fora do parser', () => {
    const d: ViewDominio = {
      id: 'g',
      readme: null,
      conceitos: Array.from({ length: MAX_CONCEITOS_POR_DOMINIO + 3 }, (_, i) => `concept:c${i}`),
      servicos: Array.from({ length: MAX_SERVICOS_POR_DOMINIO + 3 }, (_, i) => svc(i)),
    }
    const lista = Array.from({ length: MAX_DOMINIOS + 3 }, (_, i) => ({ ...d, id: `d${i}` }))
    const capped = capDominios(lista)
    expect(capped).toHaveLength(MAX_DOMINIOS)
    expect(capped[0].servicos).toHaveLength(MAX_SERVICOS_POR_DOMINIO)
    expect(capped[0].conceitos).toHaveLength(MAX_CONCEITOS_POR_DOMINIO)
    expect(capDominios(undefined)).toEqual([])

    const html = render(comDominios([d]), 'g')
    expect(html).toContain(`Serviços (${MAX_SERVICOS_POR_DOMINIO})`)
    expect(html).toContain(`Conceitos (${MAX_CONCEITOS_POR_DOMINIO})`)
    expect(count(html, /<tr>/g)).toBe(MAX_SERVICOS_POR_DOMINIO + 1)
  })
})
