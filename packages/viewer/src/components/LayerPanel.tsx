import { columnOf, COLUMN_TITLE, isStub } from '../graph/viewElements'
import type { ViewLib, ViewNode } from '../types'

type Neighbors = { calls: ViewNode[]; calledBy: ViewNode[] }

type Props = {
  node: ViewNode | null
  neighbors: Neighbors
  lib: ViewLib | null
  libNodes: ViewNode[]
  canFocus: (id: string) => boolean
  onSelect: (id: string) => void
  onOpenDoc: (path: string) => void
  onEnterFocus: (id: string) => void
  onClose: () => void
}

/** Seção da ficha cujos itens são caminhos de documento (viram link para a gaveta). */
const DOC_SECTIONS = new Set(['Documentos'])
const looksLikePath = (s: string) => /\.md$/i.test(s) && !/\s/.test(s)

function NodeList({ title, nodes, onSelect }: { title: string; nodes: ViewNode[]; onSelect: (id: string) => void }) {
  if (!nodes.length) return null
  return (
    <section className="conn">
      <h3>
        {title} ({nodes.length})
      </h3>
      {nodes.map((n) => (
        <button key={n.id} type="button" className="conn-row" onClick={() => onSelect(n.id)}>
          <span className={`layer-dot lc-${columnOf(n)}${isStub(n) ? ' stub' : ''}`} aria-hidden="true" />
          <span>{n.label}</span>
          <span className="rel">{n.kind === 'service' ? n.camada : COLUMN_TITLE[columnOf(n)]}</span>
        </button>
      ))}
    </section>
  )
}

/** Painel da visão por camada/domínio: ficha do nó, "Quem usa a lib X" ou o guia de leitura. */
export function LayerPanel({ node, neighbors, lib, libNodes, canFocus, onSelect, onOpenDoc, onEnterFocus, onClose }: Props) {
  if (node) {
    const col = columnOf(node)
    const stub = isStub(node)
    return (
      <aside className="panel layer-panel" aria-label="Ficha do nó">
        <header className="panel-head">
          <div>
            <div className="panel-type">
              <span className="layer-chip">
                <span className={`layer-dot lc-${col}`} aria-hidden="true" />
                {COLUMN_TITLE[col]}
              </span>
              {stub && (
                <span className="layer-chip">
                  <span className="layer-dot stub" aria-hidden="true" />
                  sem análise
                </span>
              )}
            </div>
            <h2>{node.label}</h2>
            {node.full !== node.label && <p className="panel-sub">{node.full}</p>}
            <code className="panel-id">{node.id}</code>
          </div>
          <button type="button" className="btn ghost" onClick={onClose} aria-label="Fechar ficha">
            ×
          </button>
        </header>
        {stub && (
          <p className="layer-note" role="note">
            Serviço ainda não analisado no corpus: aparece porque outro serviço fala com ele.
          </p>
        )}
        <section aria-labelledby="layer-ficha-title">
          <h3 id="layer-ficha-title">Ficha</h3>
          <dl className="meta">
            {Object.entries(node.meta).map(([k, v]) => (
              <div key={k}>
                <dt>{k}</dt>
                <dd>{v}</dd>
              </div>
            ))}
            <div>
              <dt>Domínio</dt>
              <dd>{node.domain}</dd>
            </div>
            <div>
              <dt>Fonte</dt>
              <dd>{node.source ? <code>{node.source}</code> : 'sem ficha no corpus'}</dd>
            </div>
          </dl>
          <div className="panel-actions">
            <button
              type="button"
              className="btn primary"
              disabled={!node.source}
              onClick={() => node.source && onOpenDoc(node.source)}
            >
              Ler documento
            </button>
            {canFocus(node.id) && (
              <button type="button" className="btn" onClick={() => onEnterFocus(node.id)}>
                Entrar no Focus
              </button>
            )}
          </div>
        </section>
        <NodeList title="Chama" nodes={neighbors.calls} onSelect={onSelect} />
        <NodeList title="É chamado por" nodes={neighbors.calledBy} onSelect={onSelect} />
        {Object.entries(node.ficha).map(([section, items]) => (
          <section key={section} className="layer-ficha">
            <h3>
              {section} ({items.length})
            </h3>
            <ul>
              {items.map((item) => (
                <li key={item}>
                  {DOC_SECTIONS.has(section) && looksLikePath(item) ? (
                    <button type="button" className="btn link-inline" onClick={() => onOpenDoc(item)}>
                      {item}
                    </button>
                  ) : (
                    item
                  )}
                </li>
              ))}
            </ul>
          </section>
        ))}
      </aside>
    )
  }

  if (lib) {
    return (
      <aside className="panel layer-panel" aria-label="Quem usa a lib">
        <h2>Quem usa {lib.label}</h2>
        <p className="panel-sub">
          {libNodes.length} {libNodes.length === 1 ? 'aplicação' : 'aplicações'}. Visão sob demanda: a lib não é nó
          do grafo.
        </p>
        <NodeList title="Aplicações" nodes={libNodes} onSelect={onSelect} />
      </aside>
    )
  }

  return (
    <aside className="panel empty layer-panel" aria-label="Como ler este grafo">
      <h2 className="panel-empty-title">Como ler este grafo</h2>
      <p>
        O grafo mostra só <strong>quem fala com quem</strong>: aplicações (com a camada), API e banco quando são
        compartilhados, tópicos com produtor e consumidor, e terceiros na borda.
      </p>
      <p>
        Banco de um dono, libs, APIs 1 para 1, plataforma, regras e documentos ficam na <strong>ficha</strong> (clique
        num nó).
      </p>
      <p className="muted">
        Borda tracejada = serviço ainda sem análise. Plataforma (config e deploy) fica oculta: ligue em "Mostrar
        plataforma". Duplo clique num serviço abre o Focus.
      </p>
    </aside>
  )
}
