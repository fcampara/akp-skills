import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react'
import {
  extractHeadings,
  fetchDocument,
  fmText,
  rewriteWikilinks,
  splitFrontmatter,
  type DocLoad,
} from '../data/docs'
import { lintEntryFor, sealsFor, type LintReport } from '../data/freshness'
import type { Relation } from '../data/relations'
import { typeLabel } from '../graph/cyElements'
import type { GraphNode } from '../types'
import { SealList } from './FreshnessSeal'
import { MarkdownView, type NodeTarget } from './MarkdownView'

type Props = {
  path: string
  sec: string | null
  lint: LintReport | null
  resolveNode: (target: string) => NodeTarget
  /** Nó descrito pelo documento (id do frontmatter ou `source`). */
  nodeFor: (path: string, fmId: string | null) => GraphNode | null
  relationsFor: (node: GraphNode) => Relation[]
  labelOf: (id: string) => string
  /** Nó desenhado para "Ver no grafo" (o próprio ou o que o documento descreve). */
  graphTargetFor: (node: GraphNode | null) => string | null
  onClose: () => void
  onOpenNode: (id: string) => void
  onOpenDoc: (path: string, sec?: string | null) => void
  onSection: (slug: string | null) => void
}

export function ReadingDrawer({
  path,
  sec,
  lint,
  resolveNode,
  nodeFor,
  relationsFor,
  labelOf,
  graphTargetFor,
  onClose,
  onOpenNode,
  onOpenDoc,
  onSection,
}: Props) {
  const [load, setLoad] = useState<{ path: string; result: DocLoad; t0: number } | null>(null)
  const [attempt, setAttempt] = useState(0)
  const [renderMs, setRenderMs] = useState<number | null>(null)
  const bodyRef = useRef<HTMLDivElement>(null)
  const closeRef = useRef<HTMLButtonElement>(null)

  useEffect(() => {
    let alive = true
    const t0 = performance.now()
    setRenderMs(null)
    fetchDocument(path).then((result) => alive && setLoad({ path, result, t0 }))
    return () => {
      alive = false
    }
  }, [path, attempt])

  // Foco entra na gaveta ao abrir.
  useEffect(() => {
    closeRef.current?.focus()
  }, [path])

  // Esc fecha.
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && !e.defaultPrevented) {
        e.preventDefault()
        onClose()
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose])

  const current = load && load.path === path ? load : null
  const text = current && 'text' in current.result ? current.result.text : null
  const parsed = useMemo(() => (text != null ? splitFrontmatter(text) : null), [text])
  const markdown = useMemo(() => (parsed ? rewriteWikilinks(parsed.body) : ''), [parsed])
  const headings = useMemo(() => (parsed ? extractHeadings(parsed.body) : []), [parsed])
  const fm = parsed?.frontmatter ?? {}
  const fmId = fmText(fm, 'id')
  const node = useMemo(() => (parsed ? nodeFor(path, fmId) : null), [parsed, nodeFor, path, fmId])
  const seals = sealsFor(lintEntryFor(lint, path))
  const relations = useMemo(() => (node ? relationsFor(node) : []), [node, relationsFor])
  const graphTarget = graphTargetFor(node)

  const firstH1 = headings.find((h) => h.depth === 1)
  const title = fmText(fm, 'title') ?? firstH1?.text ?? node?.label ?? path.split('/').pop() ?? path
  const toc = headings.filter((h) => h.depth >= 2 && h.depth <= 3)

  const scrollTo = useCallback((slug: string) => {
    const el = bodyRef.current?.querySelector<HTMLElement>(`[id="${CSS.escape(slug)}"]`)
    if (el) {
      el.scrollIntoView({ block: 'start' })
      el.setAttribute('tabindex', '-1')
      el.focus({ preventScroll: true })
    }
  }, [])

  // Tempo até o documento aparecer na tela e rolagem para ?sec=.
  useLayoutEffect(() => {
    if (!current || text == null) return
    setRenderMs(performance.now() - current.t0)
    if (sec) scrollTo(sec)
    else bodyRef.current?.scrollTo({ top: 0 })
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [current, text])

  const onAnchor = useCallback(
    (slug: string) => {
      scrollTo(slug)
      onSection(slug)
    },
    [scrollTo, onSection],
  )
  const openDoc = useCallback((p: string, hash?: string) => onOpenDoc(p, hash || null), [onOpenDoc])

  const meta: [string, string | null][] = [
    ['tipo', fmText(fm, 'type') ? typeLabel(fmText(fm, 'type')!) : node ? typeLabel(node.type) : null],
    ['domínio', fmText(fm, 'domain') ?? node?.domain ?? null],
    ['repo', fmText(fm, 'repo') ?? fmText(fm, 'analyzed_repo')],
    ['status', fmText(fm, 'status')],
    ['confiança', fmText(fm, 'confidence')],
  ]

  return (
    <div className="drawer-layer">
      <div className="drawer-scrim" onClick={onClose} aria-hidden="true" />
      <section className="drawer" role="dialog" aria-modal="false" aria-labelledby="drawer-title">
        <header className="drawer-head">
          <div className="drawer-title-row">
            <h2 id="drawer-title">{text != null ? title : 'Leitura'}</h2>
            <button ref={closeRef} type="button" className="btn ghost" onClick={onClose} aria-label="Fechar leitura (Esc)">
              ×
            </button>
          </div>
          <p className="drawer-path">
            <code>{path}</code>
          </p>
          {text != null && (
            <>
              <p className="drawer-meta">
                <SealList seals={seals} />
                {meta
                  .filter(([, v]) => v)
                  .map(([k, v]) => (
                    <span key={k} className="drawer-meta-item">
                      <span className="muted">{k}:</span> {v}
                    </span>
                  ))}
              </p>
              {parsed?.frontmatterError && (
                <p className="warn">Frontmatter inválido: o cabeçalho YAML deste documento não pôde ser lido.</p>
              )}
              {toc.length > 0 && (
                <nav className="drawer-toc" aria-label="Nesta página">
                  <span className="muted">Nesta página:</span>
                  <ul>
                    {toc.map((h) => (
                      <li key={h.slug} className={h.depth === 3 ? 'sub' : ''}>
                        <a
                          href={`#${h.slug}`}
                          onClick={(e) => {
                            e.preventDefault()
                            onAnchor(h.slug)
                          }}
                        >
                          {h.text}
                        </a>
                      </li>
                    ))}
                  </ul>
                </nav>
              )}
            </>
          )}
        </header>

        <div className="drawer-body" ref={bodyRef}>
          {!current && (
            <p role="status" aria-live="polite" className="muted">
              Carregando documento…
            </p>
          )}
          {current && 'error' in current.result && current.result.error === 'not_found' && (
            <p role="alert" className="md-dangling">
              Documento não encontrado (link sem destino): <code>{path}</code>
            </p>
          )}
          {current && 'error' in current.result && current.result.error === 'failed' && (
            <div role="alert">
              <p>Não foi possível carregar o documento.</p>
              <button type="button" className="btn" onClick={() => setAttempt((n) => n + 1)}>
                Tentar de novo
              </button>
            </div>
          )}
          {text != null && (
            <article className="md">
              <MarkdownView
                markdown={markdown}
                fromDoc={path}
                resolveNode={resolveNode}
                onOpenNode={onOpenNode}
                onOpenDoc={openDoc}
                onAnchor={onAnchor}
              />
            </article>
          )}
          {text != null && node && (
            <section className="drawer-rel" aria-labelledby="drawer-rel-title">
              <h3 id="drawer-rel-title">Relações</h3>
              {relations.length === 0 && <p className="muted">Sem relações registradas no grafo.</p>}
              <ul>
                {relations.map((r) => (
                  <li key={`${r.dir}-${r.edge.id}`}>
                    <span className="rel-dir" aria-hidden="true">
                      {r.dir === 'out' ? '→' : '←'}
                    </span>{' '}
                    <span className="muted">{r.label}</span>{' '}
                    <button type="button" className="btn link-inline" onClick={() => onOpenNode(r.other)}>
                      {labelOf(r.other)}
                    </button>
                  </li>
                ))}
              </ul>
            </section>
          )}
        </div>

        <footer className="drawer-foot">
          <button
            type="button"
            className="btn"
            disabled={!graphTarget}
            onClick={() => graphTarget && onOpenNode(graphTarget)}
          >
            Ver no grafo
          </button>
          {renderMs != null && <span className="muted">aberto em {Math.round(renderMs)} ms</span>}
        </footer>
      </section>
    </div>
  )
}
