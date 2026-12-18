import Markdown, { type Components } from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { useMemo, type ReactNode } from 'react'
import { classifyLink, makeSlugger, safeUrlTransform } from '../data/docs'

/** Destino de um link `[[id]]`: nó desenhado, documento, ou nada. */
export type NodeTarget = { kind: 'node'; id: string } | { kind: 'doc'; path: string; id?: string } | null

export type MarkdownViewProps = {
  /** Markdown já com os wikilinks trocados por `akp:node/…`. */
  markdown: string
  /** Caminho do documento (base dos links relativos). */
  fromDoc: string
  resolveNode: (target: string) => NodeTarget
  onOpenNode: (id: string) => void
  onOpenDoc: (path: string, hash?: string) => void
  onAnchor?: (slug: string) => void
  /** Sem ids nos títulos (resumo no painel). */
  plain?: boolean
}

type HastNode = { type: string; tagName?: string; value?: string; properties?: Record<string, unknown>; children?: HastNode[] }

function textOf(node: HastNode): string {
  if (node.type === 'text') return node.value ?? ''
  return (node.children ?? []).map(textOf).join('')
}

/** Plugin rehype: `id` nos títulos com o mesmo slug do sumário. */
function rehypeHeadingIds() {
  return (tree: HastNode) => {
    const slug = makeSlugger()
    const walk = (node: HastNode) => {
      if (node.type === 'element' && node.tagName && /^h[1-6]$/.test(node.tagName)) {
        node.properties = { ...(node.properties ?? {}), id: slug(textOf(node).trim()) }
        return
      }
      node.children?.forEach(walk)
    }
    walk(tree)
  }
}

function Dangling({ children }: { children: ReactNode }) {
  return (
    <span className="md-dangling" title="link sem destino">
      {children} <span className="md-dangling-tag">(link sem destino)</span>
    </span>
  )
}

export function MarkdownView({
  markdown,
  fromDoc,
  resolveNode,
  onOpenNode,
  onOpenDoc,
  onAnchor,
  plain,
}: MarkdownViewProps) {
  const components = useMemo<Components>(
    () => ({
      a({ href, children }) {
        const link = classifyLink(href, fromDoc)
        switch (link.kind) {
          case 'external':
            return (
              <a href={link.href} target="_blank" rel="noreferrer">
                {children}
              </a>
            )
          case 'anchor':
            return (
              <a
                href={`#${link.slug}`}
                onClick={(e) => {
                  e.preventDefault()
                  onAnchor?.(link.slug)
                }}
              >
                {children}
              </a>
            )
          case 'node': {
            const t = resolveNode(link.target)
            if (!t) return <Dangling>{children}</Dangling>
            return (
              <a
                href={t.kind === 'doc' ? `?doc=${encodeURIComponent(t.path)}` : `?sel=${encodeURIComponent(t.id)}`}
                className="md-node-link"
                onClick={(e) => {
                  e.preventDefault()
                  if (t.kind === 'node') onOpenNode(t.id)
                  else onOpenDoc(t.path)
                }}
              >
                {children}
              </a>
            )
          }
          case 'doc':
            if (!/\.md$/i.test(link.path)) return <Dangling>{children}</Dangling>
            return (
              <a
                href={`?doc=${encodeURIComponent(link.path)}`}
                onClick={(e) => {
                  e.preventDefault()
                  onOpenDoc(link.path, link.hash)
                }}
              >
                {children}
              </a>
            )
          default:
            return <Dangling>{children}</Dangling>
        }
      },
      // Nada de imagem remota ou relativa: só o texto alternativo.
      img({ alt }) {
        return <span className="md-img">[imagem{alt ? `: ${alt}` : ''}]</span>
      },
      table({ children }) {
        return (
          <div className="md-scroll" tabIndex={0} role="region" aria-label="Tabela">
            <table>{children}</table>
          </div>
        )
      },
      pre({ children }) {
        return (
          <pre className="md-pre" tabIndex={0}>
            {children}
          </pre>
        )
      },
    }),
    [fromDoc, resolveNode, onOpenNode, onOpenDoc, onAnchor],
  )

  return (
    <Markdown
      remarkPlugins={[remarkGfm]}
      rehypePlugins={plain ? [] : [rehypeHeadingIds]}
      urlTransform={safeUrlTransform}
      skipHtml
      components={components}
    >
      {markdown}
    </Markdown>
  )
}
