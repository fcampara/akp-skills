import type { GraphMeta, GraphNode } from '../types'
import { gcpScopeLabel } from '../data/graph'

type Props = {
  gcpScopes: string[]
  types: string[]
  selectedGcpScope: string
  selectedTypes: Set<string>
  layoutOptions: GraphNode[]
  selectedLayoutId: string
  query: string
  meta: GraphMeta
  visibleCount: number
  edgeCount: number
  edgeGap: boolean
  flowEdgesOnly: boolean
  onGcpScope: (scope: string) => void
  onToggleType: (t: string) => void
  onSelectLayout: (layoutId: string) => void
  onQuery: (q: string) => void
  onResetTypes: () => void
  onFlowPreset: () => void
  onToggleFlowEdges: () => void
  focusMode?: boolean
  focusLabel?: string | null
  hubsCutCount?: number
  includeRuntime?: boolean
  noMessagePath?: boolean
  onExitFocus?: () => void
  onToggleRuntime?: () => void
}

export function Toolbar({
  gcpScopes,
  types,
  selectedGcpScope,
  selectedTypes,
  layoutOptions,
  selectedLayoutId,
  query,
  meta,
  visibleCount,
  edgeCount,
  edgeGap,
  flowEdgesOnly,
  onGcpScope,
  onToggleType,
  onSelectLayout,
  onQuery,
  onResetTypes,
  onFlowPreset,
  onToggleFlowEdges,
  focusMode = false,
  focusLabel = null,
  hubsCutCount = 0,
  includeRuntime = true,
  noMessagePath = false,
  onExitFocus = () => {},
  onToggleRuntime = () => {},
}: Props) {
  return (
    <header className="toolbar">
      <div className="brand">
        <strong>CERC Knowledge</strong>
        <span className="muted">{focusMode ? 'viewer · Focus SDG' : 'viewer · Sub Flows'}</span>
        {focusMode && focusLabel && (
          <span className="breadcrumb">Inventário → Focus: {focusLabel}</span>
        )}
      </div>

      {focusMode && (
        <div className="focus-actions">
          <button type="button" className="btn" onClick={onExitFocus}>
            Sair do Focus
          </button>
          <button
            type="button"
            className={`chip ${includeRuntime ? 'on' : ''}`}
            onClick={onToggleRuntime}
            title="Mostrar/ocultar faixa Runtime no grafo"
          >
            Runtime
          </button>
        </div>
      )}

      <label className="field">
        <span>GCP</span>
        <select
          value={selectedGcpScope}
          onChange={(e) => onGcpScope(e.target.value)}
          title="Família de projeto GCP do nó (deploy_project / gcp_project_pattern). Sync e async do mesmo domínio de negócio podem cair em projetos diferentes."
        >
          {gcpScopes.map((s) => (
            <option key={s} value={s}>
              {gcpScopeLabel(s)}
            </option>
          ))}
        </select>
      </label>

      <label className="field layout-pick">
        <span>Layout</span>
        <select
          value={selectedLayoutId}
          onChange={(e) => onSelectLayout(e.target.value)}
          title="Abre o Focus do layout (TB/CSD) — layouts não aparecem no inventário"
        >
          <option value="">— escolher layout —</option>
          {layoutOptions.map((n) => (
            <option key={n.id} value={n.id}>
              {n.label}
              {n.attrs.aliases?.length ? ` (${n.attrs.aliases.slice(0, 2).join(', ')})` : ''}
            </option>
          ))}
        </select>
      </label>

      <label className="field grow">
        <span>Busca</span>
        <input
          value={query}
          onChange={(e) => onQuery(e.target.value)}
          placeholder="id, label, alias… (ex. issue)"
          type="search"
        />
      </label>

      <div className="types">
        <div className="types-head">
          <span>Tipos</span>
          <div className="type-actions">
            <button
              type="button"
              className="btn link"
              onClick={onFlowPreset}
              title="Pipeline: api + service + topic (sem database) · só fluxo"
            >
              fluxo
            </button>
            <button
              type="button"
              className="btn link"
              onClick={onResetTypes}
              title="Liga api, database, service e topic (DB no trilho inferior)"
            >
              todos
            </button>
          </div>
        </div>
        <div className="chips">
          {types.map((t) => (
            <button
              key={t}
              type="button"
              className={`chip ${selectedTypes.has(t) ? 'on' : ''}`}
              onClick={() => onToggleType(t)}
            >
              {t}
            </button>
          ))}
        </div>
      </div>

      <label className="field check">
        <span>Arestas</span>
        <button
          type="button"
          className={`chip ${flowEdgesOnly ? 'on' : ''}`}
          onClick={onToggleFlowEdges}
          title="Oculta uses/integrates_with entre serviços (exceto fachada HTTP → api:)"
        >
          {flowEdgesOnly
            ? 'só fluxo (publishes/consumes/owns + HTTP→api)'
            : 'todas (incl. libs)'}
        </button>
      </label>

      <div className="stats muted">
        {focusMode ? (
          <>
            {visibleCount} nós · {edgeCount} edges · hubs cortados: {hubsCutCount}
            {noMessagePath && (
              <span className="warn"> · sem caminho de mensagem no grafo</span>
            )}
          </>
        ) : (
          <>
            {visibleCount} nós · {edgeCount} edges
            {edgeGap && <span className="warn"> · sem conexões — clique um nó ou ative “todas”</span>}
            {' · '}
            graph {meta.counts.nodes}/{meta.counts.edges}
          </>
        )}
      </div>
    </header>
  )
}
