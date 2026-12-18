import { useState, type ReactNode } from 'react'
import { gcpScopeLabel } from '../data/graph'
import { GRAPH_TYPES } from '../graph/cyElements'
import type { GraphNode } from '../types'

type Props = {
  gcpScopes: string[]
  selectedGcpScope: string
  onGcpScope: (scope: string) => void
  layoutOptions: GraphNode[]
  selectedLayoutId: string
  onSelectLayout: (layoutId: string) => void
  typeCounts: Map<string, number>
  selectedTypes: Set<string>
  onToggleType: (t: string) => void
  onAllTypes: () => void
  flowEdgesOnly: boolean
  onToggleFlowEdges: () => void
  highlight: string
  onHighlight: (q: string) => void
  /** Enter no campo: seleciona e centraliza o próximo nó destacado. */
  onHighlightNext?: () => void
  focusMode: boolean
  focusLabel: string | null
  includeRuntime: boolean
  onToggleRuntime: () => void
  onExitFocus: () => void
  /** Primeiro grupo da barra (ex.: troca de modo da visão geral). */
  leading?: ReactNode
}

/** Barra do grafo: escopo, legenda = filtro de tipos, arestas e destaque. */
export function Toolbar({
  gcpScopes,
  selectedGcpScope,
  onGcpScope,
  layoutOptions,
  selectedLayoutId,
  onSelectLayout,
  typeCounts,
  selectedTypes,
  onToggleType,
  onAllTypes,
  flowEdgesOnly,
  onToggleFlowEdges,
  highlight,
  onHighlight,
  onHighlightNext,
  focusMode,
  focusLabel,
  includeRuntime,
  onToggleRuntime,
  onExitFocus,
  leading,
}: Props) {
  const [open, setOpen] = useState(false)
  const allOn = GRAPH_TYPES.every((t) => selectedTypes.has(t.type) || !typeCounts.get(t.type))
  return (
    <div className="graphbar">
      <button
        type="button"
        className="btn graphbar-toggle"
        aria-expanded={open}
        aria-controls="graphbar-body"
        onClick={() => setOpen((v) => !v)}
      >
        Filtros
      </button>
      <div id="graphbar-body" className={`graphbar-body${open ? ' open' : ''}`}>
        {leading}
        {focusMode && (
          <div className="bar-group" role="group" aria-label="Focus">
            <span className="bar-label">Focus</span>
            <strong className="focus-label">{focusLabel}</strong>
            <button type="button" className="btn" onClick={onExitFocus}>
              Sair do Focus
            </button>
            <button
              type="button"
              className={`chip${includeRuntime ? ' on' : ''}`}
              aria-pressed={includeRuntime}
              onClick={onToggleRuntime}
            >
              Runtime
            </button>
          </div>
        )}

        <div className="bar-group" role="group" aria-label="Escopo">
          <label className="bar-label" htmlFor="bar-scope">
            Escopo
          </label>
          <select id="bar-scope" value={selectedGcpScope} onChange={(e) => onGcpScope(e.target.value)}>
            {gcpScopes.map((s) => (
              <option key={s} value={s}>
                {gcpScopeLabel(s)}
              </option>
            ))}
          </select>
          {layoutOptions.length > 0 && (
            <select
              aria-label="Abrir Focus de um layout"
              value={selectedLayoutId}
              onChange={(e) => onSelectLayout(e.target.value)}
            >
              <option value="">Layout…</option>
              {layoutOptions.map((n) => (
                <option key={n.id} value={n.id}>
                  {n.label}
                </option>
              ))}
            </select>
          )}
        </div>

        <div className="bar-group types" role="group" aria-label="Tipos">
          <span className="bar-label">Tipos</span>
          {GRAPH_TYPES.map((t) => {
            const on = selectedTypes.has(t.type)
            const count = typeCounts.get(t.type) ?? 0
            return (
              <button
                key={t.type}
                type="button"
                className={`chip legend${on ? ' on' : ''}`}
                aria-pressed={on}
                disabled={!count}
                onClick={() => onToggleType(t.type)}
              >
                <span className={`type-dot t-${t.type}`} aria-hidden="true" />
                {t.label} <span className="chip-count">{count}</span>
              </button>
            )
          })}
          {!allOn && (
            <button type="button" className="btn small" onClick={onAllTypes}>
              Todos
            </button>
          )}
        </div>

        <div className="bar-group" role="group" aria-label="Arestas">
          <span className="bar-label">Arestas</span>
          <button
            type="button"
            className={`chip${flowEdgesOnly ? ' on' : ''}`}
            aria-pressed={flowEdgesOnly}
            onClick={onToggleFlowEdges}
          >
            Só fluxo
          </button>
        </div>

        <div className="bar-group" role="group" aria-label="Destacar">
          <label className="bar-label" htmlFor="bar-hl">
            Destacar
          </label>
          <input
            id="bar-hl"
            type="search"
            value={highlight}
            placeholder="nome ou id"
            aria-describedby="bar-hl-hint"
            onChange={(e) => onHighlight(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter' && onHighlightNext) {
                e.preventDefault()
                onHighlightNext()
              }
            }}
          />
          <span id="bar-hl-hint" className="sr-only">
            Enter seleciona e centraliza o próximo nó destacado.
          </span>
        </div>
      </div>
    </div>
  )
}
