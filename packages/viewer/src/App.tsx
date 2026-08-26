import { useEffect, useMemo, useState } from 'react'
import {
  allEdges,
  allNodes,
  filterEdges,
  filterNodes,
  graphMeta,
  highlightMatch,
  listGcpScopes,
  loadGraph,
  subgraphForGcpScope,
} from './data/graph'
import { applyFocusFilters } from './data/applyFocusFilters'
import { buildEgoGraph } from './data/egoGraph'
import { resolveHubIds } from './data/hubs'
import { projectHiddenTopics, topicsAreHidden } from './data/projectHiddenTopics'
import { DetailPanel } from './components/DetailPanel'
import { GraphCanvas } from './components/GraphCanvas'
import { Toolbar } from './components/Toolbar'
import './App.css'

/** Tipos no inventário (layout fica só no select da topbar — evita poluir o canvas). */
export const GRAPH_FILTER_TYPES = ['api', 'database', 'service', 'topic'] as const

/** Preset fluxo: pipeline de mensagem — DB fica de fora (ligar chip `database` p/ trilho). */
const FLOW_TYPES = new Set<string>(['service', 'topic', 'api'])

export default function App() {
  const [ready, setReady] = useState(false)
  const [error, setError] = useState<string | null>(null)
  useEffect(() => {
    loadGraph()
      .then(() => setReady(true))
      .catch(() =>
        setError(
          'Grafo indisponível. Rode build_graph.py --context <root> e recarregue.',
        ),
      )
  }, [])
  if (error) return <div className="graph-unavailable">{error}</div>
  if (!ready) return <div className="graph-unavailable">Carregando grafo…</div>
  return <ViewerApp />
}

function ViewerApp() {
  const gcpScopes = useMemo(() => ['*', ...listGcpScopes(allNodes)], [])
  const types = useMemo(() => [...GRAPH_FILTER_TYPES], [])
  const layoutOptions = useMemo(
    () =>
      allNodes
        .filter((n) => n.type === 'layout')
        .slice()
        .sort((a, b) => a.label.localeCompare(b.label, 'pt-BR')),
    [],
  )
  const [gcpScope, setGcpScope] = useState('*')
  const [selectedTypes, setSelectedTypes] = useState<Set<string>>(new Set(FLOW_TYPES))
  const [flowEdgesOnly, setFlowEdgesOnly] = useState(true)
  const [query, setQuery] = useState('')
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const [focusServiceId, setFocusServiceId] = useState<string | null>(null)
  const [includeRuntime, setIncludeRuntime] = useState(true)
  const hubIds = useMemo(() => resolveHubIds(allNodes), [])
  const selectedLayoutId =
    focusServiceId?.startsWith('layout:') ? focusServiceId : ''

  const { nodes: scopeNodes, edges: scopeEdges } = useMemo(
    () => subgraphForGcpScope(gcpScope, allNodes, allEdges),
    [gcpScope],
  )

  const inventory = useMemo(() => {
    const baseNodes = filterNodes(scopeNodes, { types: selectedTypes, query: '' })
    const baseIds = new Set(baseNodes.map((n) => n.id))
    const baseEdges = filterEdges(
      scopeEdges.filter((e) => baseIds.has(e.from) && baseIds.has(e.to)),
      { flowOnly: flowEdgesOnly, focusId: null },
    )
    const projected = projectHiddenTopics(baseNodes, baseEdges, {
      hideTopics: topicsAreHidden(selectedTypes),
      hubIds,
      catalogEdges: scopeEdges,
      catalogNodes: scopeNodes,
    })
    return {
      nodes: projected.nodes,
      edges: filterEdges(projected.edges, { flowOnly: flowEdgesOnly, focusId: null }),
    }
  }, [scopeNodes, scopeEdges, selectedTypes, flowEdgesOnly, hubIds])

  const ego = useMemo(() => {
    if (!focusServiceId) return null
    const raw = buildEgoGraph(focusServiceId, allNodes, allEdges, {
      hubIds,
      includeRuntime,
    })
    // Layout não é chip do inventário — no Focus do layout, força o tipo visível.
    const types = focusServiceId.startsWith('layout:')
      ? new Set([...selectedTypes, 'layout'])
      : selectedTypes
    return applyFocusFilters(raw, {
      types,
      focusId: focusServiceId,
      flowEdgesOnly,
      hubIds,
    })
  }, [focusServiceId, hubIds, includeRuntime, selectedTypes, flowEdgesOnly])

  const canvasNodes = ego?.nodes ?? inventory.nodes
  const canvasEdges = ego?.edges ?? inventory.edges
  const edgeGap = canvasNodes.length > 1 && canvasEdges.length === 0

  const highlighted = useMemo(() => {
    const fromQuery = highlightMatch(inventory.nodes, query)
    if (selectedId) fromQuery.add(selectedId)
    return fromQuery
  }, [inventory.nodes, query, selectedId])

  const selectedNode = useMemo(
    () => allNodes.find((n) => n.id === selectedId) || null,
    [selectedId],
  )
  const focusNode = useMemo(
    () => allNodes.find((n) => n.id === focusServiceId) || null,
    [focusServiceId],
  )
  const noMessagePath = Boolean(
    ego &&
      (ego.bands.find((band) => band.id === 'upstream')?.nodeIds.length ?? 0) === 0 &&
      (ego.bands.find((band) => band.id === 'downstream')?.nodeIds.length ?? 0) === 0,
  )

  function handleSelect(id: string | null) {
    if (!id) {
      setSelectedId(null)
      return
    }
    setSelectedId(id)
    if (
      !focusServiceId &&
      (id.startsWith('svc:') ||
        id.startsWith('layout:') ||
        id.startsWith('db:') ||
        id.startsWith('topic:'))
    ) {
      setFocusServiceId(id)
    }
  }

  function exitFocus() {
    setFocusServiceId(null)
    setSelectedId(null)
  }

  function enterFocus(nodeId: string) {
    if (
      !nodeId.startsWith('svc:') &&
      !nodeId.startsWith('layout:') &&
      !nodeId.startsWith('db:') &&
      !nodeId.startsWith('topic:')
    ) {
      return
    }
    setFocusServiceId(nodeId)
    setSelectedId(nodeId)
  }

  function selectLayout(layoutId: string) {
    if (!layoutId) {
      if (focusServiceId?.startsWith('layout:')) exitFocus()
      return
    }
    enterFocus(layoutId)
  }

  function toggleType(t: string) {
    setSelectedTypes((prev) => {
      const next = new Set(prev)
      if (next.has(t)) {
        if (next.size === 1) return prev // não ficar sem tipo
        next.delete(t)
      } else {
        next.add(t)
      }
      return next
    })
  }

  return (
    <div className="app">
      <Toolbar
        gcpScopes={gcpScopes}
        types={types}
        selectedGcpScope={gcpScope}
        selectedTypes={selectedTypes}
        layoutOptions={layoutOptions}
        selectedLayoutId={selectedLayoutId}
        query={query}
        meta={graphMeta}
        visibleCount={canvasNodes.length}
        edgeCount={canvasEdges.length}
        edgeGap={edgeGap}
        flowEdgesOnly={flowEdgesOnly}
        focusMode={focusServiceId !== null}
        focusLabel={focusNode?.label || focusServiceId || 'Focus'}
        hubsCutCount={ego?.hubsCut.length ?? 0}
        includeRuntime={includeRuntime}
        noMessagePath={noMessagePath}
        onGcpScope={(s) => {
          setGcpScope(s)
          exitFocus()
        }}
        onToggleType={toggleType}
        onSelectLayout={selectLayout}
        onQuery={setQuery}
        onResetTypes={() => setSelectedTypes(new Set(GRAPH_FILTER_TYPES))}
        onFlowPreset={() => {
          setSelectedTypes(new Set(FLOW_TYPES))
          setFlowEdgesOnly(true)
          setGcpScope('*')
        }}
        onToggleFlowEdges={() => setFlowEdgesOnly((v) => !v)}
        onExitFocus={exitFocus}
        onToggleRuntime={() => setIncludeRuntime((value) => !value)}
      />
      <div className="main">
        <GraphCanvas
          graphNodes={canvasNodes}
          graphEdges={canvasEdges}
          highlighted={highlighted}
          selectedId={selectedId}
          dimUnrelated={false}
          onSelect={handleSelect}
          focusMode={focusServiceId !== null}
          focusServiceId={focusServiceId}
          egoBands={ego?.bands}
          hubIds={hubIds}
          onEnterFocus={enterFocus}
        />
        <DetailPanel
          node={selectedNode}
          onClose={() => setSelectedId(null)}
          onNavigate={setSelectedId}
          flowEdgesOnly={flowEdgesOnly}
          hubIds={hubIds}
          focusServiceId={focusServiceId}
        />
      </div>
    </div>
  )
}
