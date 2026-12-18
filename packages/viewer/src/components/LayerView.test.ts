import { readFileSync } from 'node:fs'
import { createElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import { parseView, type ViewLoad } from '../data/view'
import type { ViewAba, ViewModo } from '../data/urlState'
import { LayerView } from './LayerView'

const raw = JSON.parse(readFileSync(new URL('../data/fixtures/view.sample.json', import.meta.url), 'utf8'))

const loaded = (): ViewLoad => {
  const r = parseView(raw)
  if (r.status !== 'ok') throw new Error(`fixture ${r.status}`)
  return r
}

const noop = () => {}

type Opts = {
  view?: ViewLoad | null
  modo?: Exclude<ViewModo, 'completa'>
  plat?: boolean
  lib?: string | null
  hl?: string
  sel?: string | null
  aba?: ViewAba | null
  off?: ReadonlySet<string>
}

/** Tela inteira (barra, grafo e ficha) como HTML estático. */
const screen = (o: Opts = {}) =>
  renderToStaticMarkup(
    createElement(LayerView, {
      view: o.view === undefined ? loaded() : o.view,
      modo: o.modo ?? 'camadas',
      plat: o.plat ?? false,
      lib: o.lib ?? null,
      hl: o.hl ?? '',
      sel: o.sel ?? null,
      aba: o.aba ?? null,
      off: o.off ?? new Set<string>(),
      canFocus: () => true,
      onModo: noop,
      onPlat: noop,
      onLib: noop,
      onHighlight: noop,
      onToggleLegend: noop,
      onAllLegend: noop,
      onSelect: noop,
      onOpenDoc: noop,
      onEnterFocus: noop,
      onAba: noop,
    }),
  )

/** Texto sem tags, com espaços normalizados. */
const text = (html: string) =>
  html
    .replace(/<[^>]+>/g, ' ')
    .replace(/&gt;/g, '>')
    .replace(/&lt;/g, '<')
    .replace(/&amp;/g, '&')
    .replace(/\s+/g, ' ')
    .trim()

const ariaOf = (html: string) => /role="img" aria-label="([^"]*)"/.exec(html)?.[1] ?? ''

describe('tela Por camada', () => {
  it('colunas na ordem do contrato, sem plataforma por padrão, e o guia de leitura', () => {
    const html = screen()
    expect(ariaOf(html)).toBe(
      'Grafo por camada. Colunas: Frontend (1), Borda / proxy (1), BFF (1), Backend (3), Ferramentas (1), ' +
        'API compartilhada (1), Banco compartilhado (1), Tópico (1), Terceiros (1). ' +
        'Use a pesquisa (Ctrl+K) para escolher um nó pelo teclado.',
    )
    expect(html).toContain('aria-pressed="true">Por camada</button>')
    expect(text(html)).toContain('21 nós no grafo atual → 13 nesta visão · 14 ligações')
    expect(html).toContain('aria-label="Como ler este grafo"')
    // Legenda: "Sem análise" aparece (há stub); Plataforma não, com ela oculta.
    expect(text(html)).toContain('Sem análise 1')
    expect(text(html)).not.toMatch(/Plataforma \d/)
  })

  it('"Mostrar plataforma" liga a coluna Plataforma na tela e na legenda', () => {
    const html = screen({ plat: true })
    expect(ariaOf(html)).toContain('Terceiros (1), Plataforma (2).')
    expect(html).toMatch(/type="checkbox" checked=""/)
    expect(text(html)).toContain('Plataforma 2')
  })

  it('ficha do serviço sem análise: chip, nota, meta e quem chama', () => {
    const html = screen({ sel: 'ext:estoque-legado' })
    const t = text(html)
    expect(html).toContain('aria-label="Ficha do nó"')
    expect(t).toContain('Backend sem análise estoque-legado')
    expect(t).toContain('Serviço ainda não analisado no corpus: aparece porque outro serviço fala com ele.')
    expect(t).toContain('Camada backend Classe interno')
    expect(t).toMatch(/É chamado por \(\d+\)/)
  })

  it('"Quem usa a lib": painel com as aplicações e a lib escolhida no select', () => {
    const html = screen({ lib: 'lib:http-client' })
    const t = text(html)
    expect(html).toContain('aria-label="Quem usa a lib"')
    expect(t).toContain('Quem usa http-client')
    expect(t).toContain('3 aplicações')
    expect(t).toContain('Aplicações (3)')
    expect(html).toContain('<option value="lib:http-client" selected="">http-client (3)</option>')
  })

  it('"Destacar" conta só o que está desenhado (plataforma oculta e legenda desligada não contam)', () => {
    expect(text(screen({ hl: 'consul' }))).toContain('· 0 destacados')
    expect(text(screen({ hl: 'consul', plat: true }))).toContain('· 1 destacados')
    expect(text(screen({ hl: 'loja' }))).toContain('· 2 destacados')
    expect(text(screen({ hl: 'loja', off: new Set(['bff']) }))).toContain('· 1 destacados')
  })

  it('ficha lista só vizinhos desenhados: coluna desligada na legenda sai de Chama / É chamado por', () => {
    const cheia = text(screen({ sel: 'svc:pedidos-api', aba: 'tecnico' }))
    expect(cheia).toContain('Chama (3)')
    expect(cheia).toContain('É chamado por (1)')
    const t = text(screen({ sel: 'svc:pedidos-api', aba: 'tecnico', off: new Set(['banco', 'bff', 'sem-analise']) }))
    expect(t).toContain('Chama (1)')
    expect(t).not.toContain('É chamado por')
  })

  it('legenda desligada some da tela e oferece "Todos"', () => {
    const html = screen({ off: new Set(['terceiro']) })
    expect(ariaOf(html)).not.toContain('Terceiros')
    expect(text(html)).toContain('Todos')
  })
})

describe('tela Por domínio', () => {
  it('caixas por domínio, sem-dominio por último, e o modo marcado', () => {
    const html = screen({ modo: 'dominios' })
    const aria = ariaOf(html)
    expect(aria.startsWith('Grafo por domínio. Caixas: ')).toBe(true)
    expect(aria).toMatch(/loja \(\d+\)/)
    expect(aria).toMatch(/pedidos \(\d+\)/)
    expect(aria).toMatch(/pagamentos \(\d+\)/)
    expect(aria.indexOf('sem-dominio')).toBeGreaterThan(aria.indexOf('pagamentos'))
    expect(html).toContain('aria-pressed="true">Por domínio</button>')
    expect(text(html)).toContain('21 nós no grafo atual → 13 nesta visão · 14 ligações')
  })

  it('ficha e "Quem usa a lib" funcionam igual no modo domínio', () => {
    expect(text(screen({ modo: 'dominios', sel: 'svc:pedidos-api', aba: 'tecnico' }))).toMatch(/Chama \(\d+\)/)
    expect(text(screen({ modo: 'dominios', lib: 'lib:ui-kit' }))).toContain('Quem usa ui-kit')
  })
})

describe('tela sem view.json', () => {
  it('ausente: mensagem com o comando de geração e saída para a visão completa', () => {
    const t = text(screen({ view: { status: 'missing' } }))
    expect(t).toContain('Sem graph/view.json no contexto. Rode build_graph.py --context <raiz> e recarregue.')
    expect(t).toContain('Abrir visão completa')
  })

  it('carregando: status sem botão', () => {
    const t = text(screen({ view: null }))
    expect(t).toContain('Carregando visão por camada…')
    expect(t).not.toContain('Abrir visão completa')
  })
})
