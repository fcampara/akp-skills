import { useMemo, useState } from 'react'
import { VIEW_BUILD_COMMAND, type ViewLoad } from '../data/view'
import type { ViewAba, ViewModo } from '../data/urlState'
import {
  buildViewElements,
  COLUMN_TITLE,
  emphasisFor,
  legendCounts,
  libUsers,
  STUB_KEY,
  VIEW_COLUMNS,
  viewNeighbors,
  viewSearch,
  visibleView,
} from '../graph/viewElements'
import type { DrawInfo } from './CyGraph'
import { LayerGraph } from './LayerGraph'
import { LayerPanel } from './LayerPanel'

const MODOS: { modo: ViewModo; label: string }[] = [
  { modo: 'camadas', label: 'Por camada' },
  { modo: 'dominios', label: 'Por domínio' },
  { modo: 'completa', label: 'Visão completa' },
]

/** Troca de modo da visão geral (também aparece na barra da visão completa). */
export function ModeSwitch({ modo, onModo }: { modo: ViewModo; onModo: (m: ViewModo) => void }) {
  return (
    <div className="bar-group" role="group" aria-label="Modo">
      <span className="bar-label">Modo</span>
      <span className="seg">
        {MODOS.map((m) => (
          <button
            key={m.modo}
            type="button"
            className={`chip${modo === m.modo ? ' on' : ''}`}
            aria-pressed={modo === m.modo}
            onClick={() => onModo(m.modo)}
          >
            {m.label}
          </button>
        ))}
      </span>
    </div>
  )
}

type Props = {
  view: ViewLoad | null
  modo: Exclude<ViewModo, 'completa'>
  plat: boolean
  lib: string | null
  hl: string
  sel: string | null
  /** Aba da ficha (`null` = padrão do nó). */
  aba: ViewAba | null
  /** Chaves da legenda desligadas (colunas e "sem análise"). */
  off: ReadonlySet<string>
  canFocus: (id: string) => boolean
  onModo: (m: ViewModo) => void
  onPlat: (on: boolean) => void
  onLib: (id: string | null) => void
  onHighlight: (q: string) => void
  onToggleLegend: (key: string) => void
  onAllLegend: () => void
  onSelect: (id: string | null) => void
  onOpenDoc: (path: string) => void
  onEnterFocus: (id: string) => void
  onAba: (aba: ViewAba | null) => void
}

/** Visão geral lida do view.json: barra, grafo Por camada/Por domínio e ficha. */
export function LayerView(p: Props) {
  const [open, setOpen] = useState(false)
  const [draw, setDraw] = useState<DrawInfo | null>(null)
  const data = p.view?.status === 'ok' ? p.view.data : null

  const filter = useMemo(() => ({ showPlatform: p.plat, off: p.off }), [p.plat, p.off])
  const elements = useMemo(() => (data ? buildViewElements(data, p.modo, filter) : null), [data, p.modo, filter])
  const visibleNodes = useMemo(() => (data ? visibleView(data, filter).nodes : []), [data, filter])
  const counts = useMemo(() => (data ? legendCounts(data, p.plat) : new Map<string, number>()), [data, p.plat])
  const byId = useMemo(() => new Map((data?.nodes ?? []).map((n) => [n.id, n])), [data])
  const lib = data && p.lib ? data.libs.find((l) => l.id === p.lib) ?? null : null
  const libNodes = useMemo(() => (data && lib ? libUsers(data, lib.id) : []), [data, lib])
  // Busca só no que está desenhado: nó oculto (plataforma ou legenda) não conta nem acende.
  const hits = useMemo(() => viewSearch(visibleNodes, p.hl), [visibleNodes, p.hl])
  const emphasis = useMemo(() => emphasisFor(lib ? libNodes : null, p.hl, hits), [lib, libNodes, p.hl, hits])
  const selected = p.sel ? byId.get(p.sel) ?? null : null
  const neighbors = useMemo(
    () => (data && selected ? viewNeighbors(data, selected.id, filter) : { calls: [], calledBy: [] }),
    [data, selected, filter],
  )
  const legendKeys = [...VIEW_COLUMNS.filter((c) => counts.get(c)), ...(counts.get(STUB_KEY) ? [STUB_KEY] : [])]

  return (
    <>
      <div className="graphbar layerbar">
        <button
          type="button"
          className="btn graphbar-toggle"
          aria-expanded={open}
          aria-controls="layerbar-body"
          onClick={() => setOpen((v) => !v)}
        >
          Filtros
        </button>
        <div id="layerbar-body" className={`graphbar-body${open ? ' open' : ''}`}>
          <ModeSwitch modo={p.modo} onModo={p.onModo} />
          {data && (
            <>
              <div className="bar-group" role="group" aria-label="Plataforma">
                <label className="bar-check">
                  <input type="checkbox" checked={p.plat} onChange={(e) => p.onPlat(e.target.checked)} /> Mostrar
                  plataforma
                </label>
              </div>
              <div className="bar-group" role="group" aria-label="Quem usa a lib">
                <label className="bar-label" htmlFor="bar-lib">
                  Quem usa a lib
                </label>
                <select id="bar-lib" value={lib?.id ?? ''} onChange={(e) => p.onLib(e.target.value || null)}>
                  <option value="">—</option>
                  {data.libs.map((l) => (
                    <option key={l.id} value={l.id}>
                      {l.label} ({l.servicos.length})
                    </option>
                  ))}
                </select>
              </div>
              <div className="bar-group" role="group" aria-label="Destacar">
                <label className="bar-label" htmlFor="bar-hl">
                  Destacar
                </label>
                <input
                  id="bar-hl"
                  type="search"
                  value={p.hl}
                  placeholder="nome"
                  onChange={(e) => p.onHighlight(e.target.value)}
                />
              </div>
              <div className="bar-group types" role="group" aria-label="Legenda">
                <span className="bar-label">Legenda</span>
                {legendKeys.map((k) => {
                  const on = !p.off.has(k)
                  return (
                    <button
                      key={k}
                      type="button"
                      className={`chip legend${on ? ' on' : ''}`}
                      aria-pressed={on}
                      onClick={() => p.onToggleLegend(k)}
                    >
                      <span
                        className={`layer-dot ${k === STUB_KEY ? 'stub' : `lc-${k}`}`}
                        aria-hidden="true"
                      />
                      {k === STUB_KEY ? 'Sem análise' : COLUMN_TITLE[k as keyof typeof COLUMN_TITLE]}{' '}
                      <span className="chip-count">{counts.get(k)}</span>
                    </button>
                  )
                })}
                {p.off.size > 0 && (
                  <button type="button" className="btn small" onClick={p.onAllLegend}>
                    Todos
                  </button>
                )}
              </div>
            </>
          )}
        </div>
      </div>

      <main className="main view-grafo" id="conteudo" tabIndex={-1}>
        {!data || !elements ? (
          <div className="canvas-wrap">
            <div className="graph-unavailable" role={p.view ? 'alert' : 'status'}>
              {!p.view && <p>Carregando visão por camada…</p>}
              {p.view?.status === 'missing' && (
                <p>
                  Sem <code>graph/view.json</code> no contexto. Rode <code>{VIEW_BUILD_COMMAND}</code> e recarregue.
                </p>
              )}
              {p.view?.status === 'invalid' && (
                <p>
                  <code>graph/view.json</code> inválido ({p.view.reason}). Rode <code>{VIEW_BUILD_COMMAND}</code> e
                  recarregue.
                </p>
              )}
              {p.view && (
                <button type="button" className="btn" onClick={() => p.onModo('completa')}>
                  Abrir visão completa
                </button>
              )}
            </div>
          </div>
        ) : (
          <>
            <div className="canvas-wrap">
              <LayerGraph
                mode={p.modo}
                elements={elements}
                selectedId={selected?.id ?? null}
                emphasis={emphasis}
                onSelect={p.onSelect}
                onEnterFocus={p.onEnterFocus}
                onDraw={setDraw}
              />
              <p className="canvas-stats" aria-live="polite">
                {`${data.stats.antes} nós no grafo atual → ${data.stats.depois} nesta visão · ${data.edges.length} ligações`}
                {draw ? ` · ${draw.nodes} desenhados · ${Math.round(draw.ms)} ms` : ' · desenhando…'}
                {p.hl.trim() && !lib && ` · ${hits.size} destacados`}
              </p>
            </div>
            <LayerPanel
              node={selected}
              neighbors={neighbors}
              lib={lib}
              libNodes={libNodes}
              canFocus={p.canFocus}
              onSelect={(id) => p.onSelect(id)}
              onOpenDoc={p.onOpenDoc}
              onEnterFocus={p.onEnterFocus}
              onClose={() => p.onSelect(null)}
              aba={p.aba}
              onAba={p.onAba}
            />
          </>
        )}
      </main>
    </>
  )
}
