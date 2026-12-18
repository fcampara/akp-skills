import { readFileSync } from 'node:fs'
import { createElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import { parseView } from '../data/view'
import type { ViewAba } from '../data/urlState'
import type { ViewNode } from '../types'
import { LayerPanel, nextTab } from './LayerPanel'
import { ProdutoContent } from './ProdutoTab'

const raw = JSON.parse(readFileSync(new URL('../data/fixtures/view.sample.json', import.meta.url), 'utf8'))
/** Cópia do mini_docs/produto/alpha.md do backend (2 regras Inferido). */
const alpha = readFileSync(new URL('../data/fixtures/produto.alpha.md', import.meta.url), 'utf8')
/** Casos de borda: Confirmado, Obsoleta, valor inválido, divergência pendente. */
const casos = readFileSync(new URL('../data/fixtures/produto.casos.md', import.meta.url), 'utf8')

const nodes = (() => {
  const r = parseView(raw)
  if (r.status !== 'ok') throw new Error(`fixture ${r.status}`)
  return new Map(r.data.nodes.map((n) => [n.id, n]))
})()

const nodeOf = (id: string): ViewNode => {
  const n = nodes.get(id)
  if (!n) throw new Error(`nó ${id} fora da fixture`)
  return n
}

const noop = () => {}

const panel = (id: string, aba: ViewAba | null = null) =>
  renderToStaticMarkup(
    createElement(LayerPanel, {
      node: nodeOf(id),
      neighbors: { calls: [], calledBy: [] },
      lib: null,
      libNodes: [],
      canFocus: () => true,
      onSelect: noop,
      onOpenDoc: noop,
      onEnterFocus: noop,
      onClose: noop,
      aba,
      onAba: noop,
    }),
  )

const produto = (text: string) =>
  renderToStaticMarkup(createElement(ProdutoContent, { text, source: 'docs/produto/alpha.md', onOpenDoc: noop }))

/** Texto sem tags, com espaços normalizados. */
const text = (html: string) =>
  html
    .replace(/<[^>]+>/g, ' ')
    .replace(/&gt;/g, '>')
    .replace(/&lt;/g, '<')
    .replace(/&amp;/g, '&')
    .replace(/&quot;/g, '"')
    .replace(/&#x27;/g, "'")
    .replace(/\s+/g, ' ')
    .trim()

/** Abas renderizadas: [rótulo, aria-selected, tabIndex, aria-controls]. */
const tabsOf = (html: string) =>
  [...html.matchAll(/<button([^>]*role="tab"[^>]*)>([^<]*)<\/button>/g)].map(([, attrs, label]) => ({
    label,
    selected: /aria-selected="true"/.test(attrs),
    tabIndex: /tabindex="(-?\d+)"/i.exec(attrs)?.[1],
    controls: /aria-controls="([^"]*)"/.exec(attrs)?.[1] ?? null,
  }))

/** Trecho de um `<li>` de regra pelo ID. */
const regraLi = (html: string, id: string) => {
  const items = html.split('<li class="produto-regra ')
  return items.find((li) => li.includes(`>${id}</code>`)) ?? ''
}

describe('abas Produto/Técnico da ficha', () => {
  it('serviço com produto abre na aba Produto, com selo da validação na linha das abas', () => {
    const html = panel('svc:fe-loja')
    expect(html).toContain('role="tablist"')
    expect(tabsOf(html)).toEqual([
      { label: 'Produto', selected: true, tabIndex: '0', controls: 'layer-tabpanel' },
      { label: 'Técnico', selected: false, tabIndex: '-1', controls: null },
    ])
    expect(html).toMatch(/role="tabpanel" id="layer-tabpanel" aria-labelledby="layer-tab-produto"/)
    expect(text(html)).toContain('Carregando aba Produto')
    expect(html).toMatch(/class="seal seal-revisar">⚠ Inferido</)
    expect(text(html)).not.toContain('Ler documento')
  })

  it('aba=tecnico mostra a ficha atual (Ficha, Ler documento, seções)', () => {
    const html = panel('svc:fe-loja', 'tecnico')
    expect(tabsOf(html).map((t) => [t.label, t.selected])).toEqual([
      ['Produto', false],
      ['Técnico', true],
    ])
    expect(html).toMatch(/aria-labelledby="layer-tab-tecnico"/)
    const t = text(html)
    expect(t).toContain('Ficha')
    expect(t).toContain('Ler documento')
    expect(t).toContain('Documentos (')
    expect(t).not.toContain('Carregando aba Produto')
  })

  it('serviço sem produto: só a aba Técnico e o aviso de quando ela nasce', () => {
    const html = panel('svc:pagamentos')
    expect(tabsOf(html).map((t) => [t.label, t.selected])).toEqual([['Técnico', true]])
    const t = text(html)
    expect(t).toContain('Este serviço ainda não tem aba Produto. Ela nasce quando um card o toca (Mapa sob demanda).')
    expect(t).toContain('Ler documento')
    expect(html).not.toMatch(/seal-(revisar|ok)/)
    // ?aba=produto num serviço sem produto cai no Técnico.
    expect(tabsOf(panel('svc:pagamentos', 'produto')).map((x) => x.label)).toEqual(['Técnico'])
  })

  it('nó que não é serviço não tem abas', () => {
    for (const id of ['topic:pedido-criado', 'db:compartilhado', 'api:catalogo']) {
      const html = panel(id)
      expect(html).not.toContain('role="tab')
      expect(text(html)).toContain('Ficha')
    }
  })

  it('nextTab: setas com volta, Home e End; outra tecla não navega', () => {
    const tabs: ViewAba[] = ['produto', 'tecnico']
    expect(nextTab(tabs, 'produto', 'ArrowRight')).toBe('tecnico')
    expect(nextTab(tabs, 'tecnico', 'ArrowRight')).toBe('produto')
    expect(nextTab(tabs, 'produto', 'ArrowLeft')).toBe('tecnico')
    expect(nextTab(tabs, 'tecnico', 'Home')).toBe('produto')
    expect(nextTab(tabs, 'produto', 'End')).toBe('tecnico')
    expect(nextTab(tabs, 'produto', 'Enter')).toBeNull()
    expect(nextTab(['tecnico'], 'tecnico', 'ArrowRight')).toBe('tecnico')
    expect(nextTab([], 'tecnico', 'Home')).toBeNull()
  })
})

describe('ProdutoContent', () => {
  it('alpha do backend: faixa amarela com ícone e texto, linhas Inferido em amarelo, sem divergência', () => {
    const html = produto(alpha)
    expect(html).toMatch(/class="produto-faixa seal-revisar"[^>]*>⚠ Inferido do código, produto ainda não confirmou</)
    expect(html.match(/<li class="produto-regra regra-inferido">/g)).toHaveLength(2)
    expect(text(html)).not.toContain('divergência')
    expect(text(html)).toContain('Regras de negócio (2)')
  })

  it('fixture de casos: faixa parcial N de M, selo de divergência só no topo, blocos como h3', () => {
    const html = produto(casos)
    const t = text(html)
    expect(t).toContain('⚠ Parcial: produto confirmou 1 de 3 regras')
    expect(t).toContain('1 divergência pendente')
    expect(html.match(/divergência pendente/g)).toHaveLength(1)
    for (const h of ['O que é', 'Quem usa', 'O que atende', 'O que não faz', 'Validação']) expect(html).toContain(`<h3>${h}</h3>`)
    expect(t).toContain('Regras de negócio (4)')
    expect(t).toContain('Abrir documento inteiro')
  })

  it('linha Inferido amarela, Confirmado com check, Obsoleta riscada e validação inválida em atenção', () => {
    const html = produto(casos)
    expect(html).toContain('<li class="produto-regra regra-inferido">')
    expect(regraLi(html, 'RALPHA-01')).toContain('<span class="seal seal-revisar">⚠ Inferido</span>')
    expect(regraLi(html, 'RALPHA-01')).toContain('confirmado no código')
    expect(regraLi(html, 'RALPHA-02')).toContain('<span class="seal seal-ok">✓ Confirmado</span>')
    expect(regraLi(html, 'RALPHA-02')).toContain('inferido')
    expect(regraLi(html, 'RALPHA-03')).toContain('seal-neutro')
    expect(regraLi(html, 'RALPHA-03')).toMatch(/<s><div class="produto-md">/)
    expect(regraLi(html, 'RALPHA-04')).toContain('seal-atencao')
    expect(regraLi(html, 'RALPHA-04')).toContain('Talvez')
  })

  it('arquivo validado mostra "Confirmado por X em DATA"', () => {
    const validado = casos
      .replace(/^validado_por:.*$/m, 'validado_por: "Pessoa Exemplo"')
      .replace(/^validado_em:.*$/m, 'validado_em: "2026-01-15"')
      .replace(/^- Estado:.*$/m, '- Estado: validado')
    const html = produto(validado)
    expect(html).toMatch(/class="produto-faixa seal-ok"[^>]*>✓ Confirmado por Pessoa Exemplo em 2026-01-15</)
    expect(text(html)).toContain('Pessoa Exemplo em 2026-01-15')
  })

  it('fora do contrato: aviso com o motivo e o documento inteiro sem frontmatter', () => {
    const html = produto('---\nid: product:x\n---\n# Qualquer\n\nTexto **livre** sem os blocos.\n')
    const t = text(html)
    expect(t).toContain('Arquivo fora do formato da aba Produto (falta o bloco')
    expect(html).toContain('<strong>livre</strong>')
    expect(t).not.toContain('product:x')
    expect(t).toContain('Abrir documento inteiro')
  })
})
