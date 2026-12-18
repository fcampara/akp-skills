import { useEffect, useMemo, useState, type ReactNode } from 'react'
import { fetchDocument, splitFrontmatter, summarize } from '../data/docs'
import { lintEntryFor, sealsFor, type LintReport } from '../data/freshness'
import type { Relation } from '../data/relations'
import { typeLabel } from '../graph/cyElements'
import type { GraphEdge, GraphNode } from '../types'
import { canFocusId } from './CyGraph'
import { SealList } from './FreshnessSeal'
import { MarkdownView, type NodeTarget } from './MarkdownView'

export type DocRef = { id: string; label: string; path: string | null }

type Props = {
  node: GraphNode | null
  docPath: string | null
  /** Análises e documentos que descrevem o nó (arestas `documents`). */
  documentedBy: DocRef[]
  relations: Relation[]
  hubIds: ReadonlySet<string>
  hubConsumers: GraphEdge[]
  lint: LintReport | null
  focusServiceId: string | null
  labelOf: (id: string) => string
  resolveNode: (target: string) => NodeTarget
  onClose: () => void
  onNavigate: (id: string) => void
  onOpenDoc: (path: string) => void
  onEnterFocus: (id: string) => void
}

type Summary = { path: string; status: 'loading' } | { path: string; status: 'ready'; text: string } | { path: string; status: 'error' }

function useSummary(path: string | null): Summary | null {
  const [state, setState] = useState<Summary | null>(null)
  useEffect(() => {
    if (!path) return setState(null)
    let alive = true
    setState({ path, status: 'loading' })
    fetchDocument(path).then((r) => {
      if (!alive) return
      if ('error' in r) setState({ path, status: 'error' })
      else setState({ path, status: 'ready', text: summarize(splitFrontmatter(r.text).body) })
    })
    return () => {
      alive = false
    }
  }, [path])
  return state && state.path === path ? state : null
}

function MetaList({ node }: { node: GraphNode }) {
  const a = node.attrs || {}
  const str = (v: unknown) => (v == null || v === '' ? null : String(v))
  const rows: [string, ReactNode][] = []
  if (node.domain) rows.push(['Domínio', node.domain])
  if (str(a.status) || str(a.confidence))
    rows.push(['Status', [str(a.status), str(a.confidence)].filter(Boolean).join(' · ')])
  if (a.deploy_platform || a.deploy_project)
    rows.push([
      'Deploy',
      [a.deploy_platform, a.deploy_product, a.deploy_project, a.deploy_namespace].filter(Boolean).map(String).join(' · '),
    ])
  if (Array.isArray(a.stack) && a.stack.length)
    rows.push([
      'Stack',
      <span className="stack-list">
        {(a.stack as string[]).map((s) => (
          <span key={s} className="stack-chip">
            {s}
          </span>
        ))}
      </span>,
    ])
  if (str(a.repo_url))
    rows.push([
      'Git',
      <a href={String(a.repo_url)} target="_blank" rel="noreferrer">
        {String(a.repo || a.repo_url)}
      </a>,
    ])
  else if (str(a.repo)) rows.push(['Repo', String(a.repo)])
  if (str(a.gcp_project_pattern)) rows.push(['Projeto GCP', <code>{String(a.gcp_project_pattern)}</code>])
  if (Array.isArray(a.publishers) && a.publishers.length)
    rows.push(['Publicadores', (a.publishers as string[]).join(', ')])
  if (Array.isArray(a.subscriptions) && a.subscriptions.length)
    rows.push(['Assinaturas', (a.subscriptions as string[]).join(', ')])
  if (!rows.length) return null
  return (
    <dl className="meta">
      {rows.map(([k, v]) => (
        <div key={k}>
          <dt>{k}</dt>
          <dd>{v}</dd>
        </div>
      ))}
    </dl>
  )
}

export function DetailPanel({
  node,
  docPath,
  documentedBy,
  relations,
  hubIds,
  hubConsumers,
  lint,
  focusServiceId,
  labelOf,
  resolveNode,
  onClose,
  onNavigate,
  onOpenDoc,
  onEnterFocus,
}: Props) {
  const summary = useSummary(node ? docPath : null)
  const seals = useMemo(() => sealsFor(lintEntryFor(lint, docPath)), [lint, docPath])
  const docSeals = useMemo(
    () => documentedBy.map((d) => ({ d, seals: sealsFor(lintEntryFor(lint, d.path)) })),
    [documentedBy, lint],
  )
  const out = relations.filter((r) => r.dir === 'out')
  const inn = relations.filter((r) => r.dir === 'in')

  if (!node) {
    return (
      <aside className="panel empty" aria-label="Ficha do nó">
        <h2 className="panel-empty-title">Nenhum nó selecionado</h2>
        <p>Clique num nó do grafo ou pesquise (Ctrl+K) para ver a ficha, o resumo do documento e as relações.</p>
        <p className="muted">Duplo clique num serviço, tópico ou banco abre o Focus.</p>
      </aside>
    )
  }

  const focusable = canFocusId(node.id)
  return (
    <aside className="panel" aria-label="Ficha do nó">
      <header className="panel-head">
        <div>
          <div className="panel-type">
            <span className={`type-dot t-${node.type}`} aria-hidden="true" /> {typeLabel(node.type)} · {relations.length}{' '}
            {relations.length === 1 ? 'relação' : 'relações'}
            {hubIds.has(node.id) && <span className="hub-badge">hub</span>}
          </div>
          <h2>{node.label}</h2>
          <code className="panel-id">{node.id}</code>
          {(seals.length > 0 || docSeals.some((x) => x.seals.length)) && (
            <div className="panel-seals">
              <SealList seals={seals} />
              {docSeals.map(({ d, seals: s }) => (
                <SealList key={d.id} seals={s} prefix={documentedBy.length > 1 ? d.label : 'Análise'} />
              ))}
            </div>
          )}
        </div>
        <button type="button" className="btn ghost" onClick={onClose} aria-label="Fechar ficha">
          ×
        </button>
      </header>

      <section className="panel-doc" aria-labelledby="panel-doc-title">
        <h3 id="panel-doc-title">Documento</h3>
        {!docPath && (
          <p className="muted" id="panel-no-doc">
            Sem documento para este nó.
          </p>
        )}
        {docPath && (!summary || summary.status === 'loading') && (
          <p className="muted" role="status">
            Carregando resumo…
          </p>
        )}
        {summary?.status === 'error' && <p className="muted">Documento indisponível.</p>}
        {summary?.status === 'ready' &&
          (summary.text ? (
            <div className="panel-summary md">
              <MarkdownView
                markdown={summary.text}
                fromDoc={docPath!}
                resolveNode={resolveNode}
                onOpenNode={onNavigate}
                onOpenDoc={(p) => onOpenDoc(p)}
                plain
              />
            </div>
          ) : (
            <p className="muted">Documento sem texto corrido no começo.</p>
          ))}
        <div className="panel-actions">
          <button
            type="button"
            className="btn primary"
            disabled={!docPath}
            aria-describedby={docPath ? undefined : 'panel-no-doc'}
            onClick={() => docPath && onOpenDoc(docPath)}
          >
            Ler documento
          </button>
          {focusable && focusServiceId !== node.id && (
            <button type="button" className="btn" onClick={() => onEnterFocus(node.id)}>
              Entrar no Focus
            </button>
          )}
        </div>
        {documentedBy.length > 0 && (
          <ul className="panel-docs">
            {documentedBy.map((d) => (
              <li key={d.id}>
                <button
                  type="button"
                  className="btn link-inline"
                  disabled={!d.path}
                  onClick={() => d.path && onOpenDoc(d.path)}
                >
                  {typeLabel(d.id.split(':')[0] === 'analysis' ? 'analysis' : 'document')}: {d.label}
                </button>
              </li>
            ))}
          </ul>
        )}
      </section>

      <section className="conn" aria-labelledby="panel-rel-title">
        <h3 id="panel-rel-title">Relações</h3>
        {!relations.length && <p className="muted">Sem relações registradas no grafo.</p>}
        {out.length > 0 && <h4 className="dep-sub">Saída</h4>}
        {out.map((r) => (
          <button key={`o-${r.edge.id}`} type="button" className="conn-row" onClick={() => onNavigate(r.other)}>
            <span className="rel">{r.label}</span>
            <span className="arrow" aria-hidden="true">
              →
            </span>
            <span>
              {labelOf(r.other)}
              {hubIds.has(r.other) && <span className="hub-badge">hub</span>}
            </span>
          </button>
        ))}
        {inn.length > 0 && <h4 className="dep-sub">Entrada</h4>}
        {inn.map((r) => (
          <button key={`i-${r.edge.id}`} type="button" className="conn-row" onClick={() => onNavigate(r.other)}>
            <span className="rel">{r.label}</span>
            <span className="arrow" aria-hidden="true">
              ←
            </span>
            <span>
              {labelOf(r.other)}
              {hubIds.has(r.other) && <span className="hub-badge">hub</span>}
            </span>
          </button>
        ))}
      </section>

      {hubConsumers.length > 0 && (
        <section className="conn">
          <h3>Consumidores do hub (não expandidos no grafo)</h3>
          {hubConsumers.map((e) => (
            <button key={e.id} type="button" className="conn-row" onClick={() => onNavigate(e.from)}>
              <span className="rel">consumido por</span>
              <span className="arrow" aria-hidden="true">
                →
              </span>
              <span>{labelOf(e.from)}</span>
            </button>
          ))}
        </section>
      )}

      <MetaList node={node} />
    </aside>
  )
}
