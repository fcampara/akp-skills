import { createElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import { MarkdownView, type NodeTarget } from '../components/MarkdownView'
import {
  classifyLink,
  docPathFor,
  extractHeadings,
  resolveRelative,
  rewriteWikilinks,
  splitFrontmatter,
  summarize,
} from './docs'

describe('splitFrontmatter', () => {
  it('separa o YAML do corpo', () => {
    const d = splitFrontmatter('---\nid: svc:a\ntype: service\n---\n# Título\n')
    expect(d.frontmatter).toEqual({ id: 'svc:a', type: 'service' })
    expect(d.body).toBe('# Título\n')
  })

  it('YAML quebrado não derruba a leitura', () => {
    const d = splitFrontmatter('---\nscope: @x\n---\ncorpo')
    expect(d.frontmatterError).toBe(true)
    expect(d.body).toBe('corpo')
  })
})

describe('extractHeadings', () => {
  it('ignora títulos dentro de código e gera slugs únicos', () => {
    const h = extractHeadings('# Visão\n```\n# não\n```\n## Integrações `x`\n## Visão\n')
    expect(h).toEqual([
      { depth: 1, text: 'Visão', slug: 'visao' },
      { depth: 2, text: 'Integrações x', slug: 'integracoes-x' },
      { depth: 2, text: 'Visão', slug: 'visao-1' },
    ])
  })
})

describe('rewriteWikilinks', () => {
  it('troca [[id]] e [[tipo:id]] fora de código', () => {
    const out = rewriteWikilinks('Ver [[svc:a]] e [[b|Bê]].\n`[[c]]`\n```\n[[d]]\n```\nif [[ "x" == y ]]')
    expect(out).toContain('[a](akp:node/svc%3Aa)')
    expect(out).toContain('[Bê](akp:node/b)')
    expect(out).toContain('`[[c]]`')
    expect(out).toContain('\n[[d]]\n')
    expect(out).toContain('[[ "x" == y ]]')
  })
})

describe('links', () => {
  it('resolve relativo pelo caminho atual e recusa sair da raiz', () => {
    expect(resolveRelative('docs/a/b/c.md', '../x.md#sec')).toEqual({ path: 'docs/a/x.md', hash: 'sec' })
    expect(resolveRelative('docs/c.md', '../../x.md')).toBeNull()
  })

  it('classifica cada tipo de link', () => {
    expect(classifyLink('akp:node/svc%3Aa', 'docs/x.md')).toEqual({ kind: 'node', target: 'svc:a' })
    expect(classifyLink('https://e.x', 'docs/x.md').kind).toBe('external')
    expect(classifyLink('#topo', 'docs/x.md')).toEqual({ kind: 'anchor', slug: 'topo' })
    expect(classifyLink('javascript:alert(1)', 'docs/x.md').kind).toBe('none')
  })
})

describe('summarize', () => {
  it('pega os primeiros parágrafos de texto corrido', () => {
    const s = summarize('# T\n\n| a |\n|---|\n\nPrimeiro\nparágrafo.\n\n- item\n\nSegundo.\n\nTerceiro.')
    expect(s).toBe('Primeiro parágrafo.\n\nSegundo.')
  })
})

describe('docPathFor', () => {
  it('usa source .md, senão o id do índice', () => {
    expect(docPathFor({ id: 'svc:a', source: 'docs\\s\\a.md' })).toBe('docs/s/a.md')
    const byId = new Map([['analysis:a', 'docs/an/a.md']])
    expect(docPathFor({ id: 'analysis:a', source: 'docs/graph/edges.yaml' }, byId)).toBe('docs/an/a.md')
    expect(docPathFor({ id: 'domain:x', source: '' }, byId)).toBeNull()
  })
})

describe('MarkdownView', () => {
  const render = (markdown: string, resolve: (t: string) => NodeTarget = () => null) =>
    renderToStaticMarkup(
      createElement(MarkdownView, {
        markdown,
        fromDoc: 'docs/a/b.md',
        resolveNode: resolve,
        onOpenNode: () => {},
        onOpenDoc: () => {},
      }),
    )

  it('não renderiza HTML bruto nem <script>', () => {
    const html = render('Antes\n\n<script>window.x=1</script>\n\n<img src=x onerror="alert(1)">\n\n[a](javascript:alert(1))')
    expect(html).not.toContain('<script')
    expect(html).not.toContain('onerror')
    expect(html).not.toContain('javascript:')
  })

  it('link sem destino, externo com noreferrer, tabela com rolagem e id no título', () => {
    const html = render(rewriteWikilinks('# Olá\n\n[[svc:nada]] [e](https://e.x)\n\n| a |\n|---|\n| 1 |\n\n![alt](https://e.x/i.png)'))
    expect(html).toContain('link sem destino')
    expect(html).toContain('rel="noreferrer"')
    expect(html).toContain('class="md-scroll"')
    expect(html).toContain('<h1 id="ola">')
    expect(html).not.toContain('<img')
  })

  it('wikilink resolvido vira link', () => {
    const html = render(rewriteWikilinks('[[svc:a]]'), () => ({ kind: 'node', id: 'svc:a' }))
    expect(html).toContain('class="md-node-link"')
  })
})
