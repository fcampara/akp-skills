import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import {
  allEdges,
  allNodes,
  filterEdges,
  filterNodes,
  highlightMatch,
  listGcpScopes,
  loadGraph,
  subgraphForGcpScope,
} from './data/graph'
import { applyFocusFilters } from './data/applyFocusFilters'
import { buildEgoGraph } from './data/egoGraph'
import { loadLint, severityCounts, type LintReport } from './data/freshness'
import { resolveHubIds } from './data/hubs'
import { projectHiddenTopics, topicsAreHidden } from './data/projectHiddenTopics'
import { relationsOf } from './data/relations'
import { docPathForId, documentedBy, findNode, nodeForDoc, type Resolver } from './data/resolve'
import { slugify } from './data/docs'
import { loadCorpusSearch, type CorpusSearch, type SearchHit } from './data/search'
import {
  DEFAULT_MODO,
  parseViewState,
  selectionNeedsCompleta,
  serializeViewState,
  trocarVisao,
  type ViewModo,
  type ViewState,
} from './data/urlState'
import { loadView, type ViewLoad } from './data/view'
import { countByType, GRAPH_TYPES, HIDDEN_EDGE_TYPES, isDrawable } from './graph/cyElements'
import { CyGraph, canFocusId, type DrawInfo } from './components/CyGraph'
import { DetailPanel } from './components/DetailPanel'
import { DominioView } from './components/DominioView'
import { HealthView } from './components/HealthView'
import { LayerView, ModeSwitch } from './components/LayerView'
import type { NodeTarget } from './components/MarkdownView'
import { ReadingDrawer } from './components/ReadingDrawer'
import { SearchBox } from './components/SearchBox'
import { Toolbar } from './components/Toolbar'
import type { GraphEdge, GraphNode } from './types'
import './App.css'

/** Tipos desenhados (legenda = filtro). Todos ligados na visão geral. */
export const GRAPH_FILTER_TYPES = GRAPH_TYPES.map((t) => t.type)

export default function App() {
  const [ready, setReady] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [attempt, setAttempt] = useState(0)
  useEffect(() => {
    setError(null)
    loadGraph()
      .then(() => setReady(true))
      .catch(() => setError('Grafo indisponível. Rode build_graph.py --context <raiz> e tente de novo.'))
  }, [attempt])
  if (error)
    return (
      <div className="graph-unavailable" role="alert">
        <p>{error}</p>
        <button type="button" className="btn" onClick={() => setAttempt((n) => n + 1)}>
          Tentar de novo
        </button>
      </div>
    )
  if (!ready)
    return (
      <div className="graph-unavailable" role="status" aria-live="polite">
        Carregando grafo…
      </div>
    )
  return <ViewerApp />
}

const URL_DEFAULTS = {
  types: new Set<string>(GRAPH_FILTER_TYPES),
  validTypes: new Set<string>(GRAPH_FILTER_TYPES),
  flow: false,
}

/** Estado da URL, descartando ids que não existem no grafo. */
function readUrlState(byId: Map<string, GraphNode>): ViewState {
  const s = parseViewState(window.location.search, URL_DEFAULTS)
  const known = (id: string | null) => (id && byId.has(id) ? id : null)
  const focus = s.focus && canFocusId(s.focus) ? known(s.focus) : null
  return { ...s, focus, sel: known(s.sel) ?? focus }
}

function ViewerApp() {
  const nodesById = useMemo(() => new Map(allNodes.map((n) => [n.id, n])), [])
  const gcpScopes = useMemo(() => ['*', ...listGcpScopes(allNodes)], [])
  const layoutOptions = useMemo(
    () => allNodes.filter((n) => n.type === 'layout').sort((a, b) => a.label.localeCompare(b.label, 'pt-BR')),
    [],
  )
  const hubIds = useMemo(() => resolveHubIds(allNodes), [])
  const labelOf = useCallback((id: string) => nodesById.get(id)?.label || id, [nodesById])

  const [vs, setVs] = useState<ViewState>(() => readUrlState(nodesById))
  const pushNext = useRef(false)
  const update = useCallback((patch: Partial<ViewState>, push = false) => {
    if (push) pushNext.current = true
    setVs((s) => ({ ...s, ...patch }))
  }, [])

  // Estado → URL. Focus, leitura e tela criam entrada no histórico (Voltar desfaz); o resto substitui.
  useEffect(() => {
    const qs = serializeViewState(vs, URL_DEFAULTS)
    const push = pushNext.current
    pushNext.current = false
    if (qs === window.location.search) return
    const url = `${window.location.pathname}${qs}${window.location.hash}`
    if (push) window.history.pushState(null, '', url)
    else window.history.replaceState(null, '', url)
  }, [vs])

  // URL → estado (Voltar/Avançar).
  useEffect(() => {
    const onPop = () => setVs(readUrlState(nodesById))
    window.addEventListener('popstate', onPop)
    return () => window.removeEventListener('popstate', onPop)
  }, [nodesById])

  // Lint (pequeno): carrega já, para os selos.
  const [lint, setLint] = useState<LintReport | null>(null)
  const [lintLoading, setLintLoading] = useState(true)
  useEffect(() => {
    loadLint().then((r) => {
      setLint(r)
      setLintLoading(false)
    })
  }, [])

  // Visão geral por camada/domínio: graph/view.json (sem ele, a tela mostra o comando para gerar).
  const [view, setView] = useState<ViewLoad | null>(null)
  useEffect(() => {
    loadView().then(setView)
  }, [])
  /** Ids do view.json; null enquanto carrega (sem view.json válido: conjunto vazio). */
  const loadedViewIds = useMemo(
    () => (view ? new Set(view.status === 'ok' ? view.data.nodes.map((n) => n.id) : []) : null),
    [view],
  )
  /** Legenda da visão por camada desligada (colunas e "sem análise"); não vai para a URL. */
  const [legendOff, setLegendOff] = useState<ReadonlySet<string>>(() => new Set())
  const toggleLegend = useCallback(
    (key: string) =>
      setLegendOff((prev) => {
        const next = new Set(prev)
        if (next.has(key)) next.delete(key)
        else next.add(key)
        return next
      }),
    [],
  )

  // Índice de busca: na primeira pesquisa, ou depois de abrir um documento (resolve [[id]] sem nó).
  const [search, setSearch] = useState<CorpusSearch | null>(null)
  useEffect(() => {
    if (!vs.doc || search) return
    const t = window.setTimeout(() => {
      loadCorpusSearch()
        .then((l) => l && setSearch(l.search))
        .catch(() => {})
    }, 400)
    return () => window.clearTimeout(t)
  }, [vs.doc, search])

  const resolver: Resolver = useMemo(
    () => ({ nodesById, pathById: search?.pathById ?? null, lint }),
    [nodesById, search, lint],
  )
  const docPathOf = useCallback((id: string) => docPathForId(id, resolver), [resolver])

  // ---- Grafo ----
  const { nodes: scopeNodes, edges: scopeEdges } = useMemo(
    () => subgraphForGcpScope(vs.gcp, allNodes, allEdges),
    [vs.gcp],
  )
  const typeCounts = useMemo(() => countByType(scopeNodes), [scopeNodes])

  const inventory = useMemo(() => {
    const baseNodes = filterNodes(scopeNodes, { types: vs.types, query: '' }).filter(isDrawable)
    const ids = new Set(baseNodes.map((n) => n.id))
    const inner = scopeEdges.filter((e) => ids.has(e.from) && ids.has(e.to) && !HIDDEN_EDGE_TYPES.has(e.type))
    const pick = (edges: GraphEdge[]) => (vs.flow ? filterEdges(edges, { flowOnly: true, focusId: null }) : edges)
    const projected = projectHiddenTopics(baseNodes, pick(inner), {
      hideTopics: topicsAreHidden(vs.types),
      hubIds,
      catalogEdges: scopeEdges,
      catalogNodes: scopeNodes,
    })
    return { nodes: projected.nodes, edges: pick(projected.edges) }
  }, [scopeNodes, scopeEdges, vs.types, vs.flow, hubIds])

  const ego = useMemo(() => {
    if (!vs.focus) return null
    const raw = buildEgoGraph(vs.focus, allNodes, allEdges, { hubIds, includeRuntime: vs.runtime })
    const types = vs.focus.startsWith('layout:') ? new Set([...vs.types, 'layout']) : vs.types
    return applyFocusFilters(raw, { types, focusId: vs.focus, flowEdgesOnly: vs.flow, hubIds })
  }, [vs.focus, vs.runtime, vs.types, vs.flow, hubIds])

  const canvasNodes = ego?.nodes ?? inventory.nodes
  const canvasEdges = ego?.edges ?? inventory.edges
  const highlighted = useMemo(() => highlightMatch(canvasNodes, vs.hl), [canvasNodes, vs.hl])

  /** Enter no "Destacar": percorre os destacados, selecionando (o grafo centraliza). */
  const highlightNext = useCallback(() => {
    const ids = canvasNodes.filter((n) => highlighted.has(n.id)).map((n) => n.id)
    if (ids.length === 0) return
    const at = vs.sel ? ids.indexOf(vs.sel) : -1
    update({ sel: ids[(at + 1) % ids.length], aba: null })
  }, [canvasNodes, highlighted, vs.sel, update])

  const [draw, setDraw] = useState<DrawInfo | null>(null)
  const firstDraw = useRef(true)
  const onDraw = useCallback((info: DrawInfo) => {
    setDraw(info)
    if (firstDraw.current && info.nodes > 0) {
      firstDraw.current = false
      performance.mark('akp:first-draw')
    }
  }, [])

  // ---- Ações ----
  /** Seleciona um nó desenhável, ajustando tipo e Focus para ele aparecer. */
  const selectInGraph = useCallback(
    (id: string, extra: Partial<ViewState> = {}, push = false) => {
      const node = nodesById.get(id)
      if (!node) return
      setVs((s) => {
        const types = s.types.has(node.type) || !URL_DEFAULTS.validTypes.has(node.type) ? s.types : new Set([...s.types, node.type])
        const inFocus = s.focus && ego?.nodes.some((n) => n.id === id)
        const focus = s.focus && !inFocus ? null : s.focus
        // Fora do view.json (ex.: lib, conceito) só a visão completa desenha o nó.
        const modo: ViewModo = selectionNeedsCompleta({ sel: id, focus, modo: s.modo }, loadedViewIds)
          ? 'completa'
          : s.modo
        // Outro nó: a aba volta ao padrão dele (o `extra` ainda pode fixar uma). Vindo do Produto
        // (lista do domínio, busca), `trocarVisao` solta o domínio, que é o filtro da busca.
        return { ...s, aba: null, ...extra, types, sel: id, focus, modo, ...trocarVisao(s, 'grafo') }
      })
      if (push) pushNext.current = true
    },
    [nodesById, ego, loadedViewIds],
  )

  // Mesma regra para `sel` vindo da URL (entrada ou Voltar) e para quando o view.json chega.
  // Trocar de modo limpa `sel` (setModo), então não volta sozinho para a completa.
  useEffect(() => {
    if (selectionNeedsCompleta({ sel: vs.sel, focus: vs.focus, modo: vs.modo }, loadedViewIds))
      update({ modo: 'completa' })
  }, [vs.sel, vs.focus, vs.modo, loadedViewIds, update])

  const opener = useRef<HTMLElement | null>(null)
  const openDoc = useCallback(
    (path: string, sec: string | null = null) => {
      if (!vs.doc) opener.current = document.activeElement instanceof HTMLElement ? document.activeElement : null
      update({ doc: path, sec }, true)
    },
    [vs.doc, update],
  )
  const closeDoc = useCallback(() => {
    update({ doc: null, sec: null }, true)
    const el = opener.current
    opener.current = null
    requestAnimationFrame(() => {
      if (el && document.contains(el)) el.focus()
      else document.getElementById('conteudo')?.focus()
    })
  }, [update])

  /** Abre um id: nó desenhável → seleciona no grafo; senão o documento dele. */
  const openNode = useCallback(
    (id: string) => {
      const node = nodesById.get(id)
      if (node && isDrawable(node)) {
        selectInGraph(id, { doc: null, sec: null }, true)
        return
      }
      const path = docPathOf(id)
      if (path) openDoc(path)
    },
    [nodesById, selectInGraph, docPathOf, openDoc],
  )

  const resolveNode = useCallback(
    (target: string): NodeTarget => {
      const node = findNode(target, allNodes, nodesById)
      if (node && isDrawable(node)) return { kind: 'node', id: node.id }
      const path = docPathOf(node?.id ?? target)
      return path ? { kind: 'doc', path, id: node?.id } : null
    },
    [nodesById, docPathOf],
  )

  const pickSearch = useCallback(
    (hit: SearchHit) => {
      const node = nodesById.get(hit.nodeId)
      if (node && isDrawable(node)) selectInGraph(node.id, { doc: null, sec: null })
      else openDoc(hit.path, hit.section ? slugify(hit.section) : null)
    },
    [nodesById, selectInGraph, openDoc],
  )

  const enterFocus = useCallback(
    (id: string) => {
      if (!canFocusId(id)) return
      update({ focus: id, sel: id }, true)
    },
    [update],
  )
  const exitFocus = useCallback(() => update({ focus: null, sel: null }, true), [update])

  const toggleType = (t: string) =>
    setVs((s) => {
      const next = new Set(s.types)
      if (next.has(t)) {
        if (next.size === 1) return s
        next.delete(t)
      } else next.add(t)
      return { ...s, types: next }
    })

  // ---- Painel ----
  const selectedNode = vs.sel ? nodesById.get(vs.sel) ?? null : null
  const panelRelations = useMemo(
    () => (selectedNode ? relationsOf(selectedNode.id, allEdges.filter((e) => !HIDDEN_EDGE_TYPES.has(e.type))) : []),
    [selectedNode],
  )
  const panelDocs = useMemo(
    () =>
      selectedNode
        ? documentedBy(selectedNode.id, allEdges).map((id) => ({ id, label: labelOf(id), path: docPathOf(id) }))
        : [],
    [selectedNode, labelOf, docPathOf],
  )
  const hubConsumers = useMemo(
    () => (selectedNode && hubIds.has(selectedNode.id) ? allEdges.filter((e) => e.to === selectedNode.id && e.type === 'consumes') : []),
    [selectedNode, hubIds],
  )

  // ---- Leitura ----
  const nodeFor = useCallback((path: string, fmId: string | null) => nodeForDoc(path, fmId, resolver, allNodes), [resolver])
  const relationsFor = useCallback((node: GraphNode) => relationsOf(node.id, allEdges), [])
  const graphTargetFor = useCallback(
    (node: GraphNode | null) => {
      if (!node) return null
      if (isDrawable(node)) return node.id
      const described = allEdges.find(
        (e) => e.type === 'documents' && e.from === node.id && nodesById.get(e.to) && isDrawable(nodesById.get(e.to)!),
      )
      return described?.to ?? null
    },
    [nodesById],
  )

  const counts = severityCounts(lint)
  const healthCount = counts.atencao + counts.revisar
  const focusNode = vs.focus ? nodesById.get(vs.focus) : null
  const layerModo = vs.view === 'grafo' && !vs.focus && vs.modo !== 'completa' ? vs.modo : null
  const setModo = (modo: ViewModo) => update({ modo, sel: null, lib: null, aba: null }, true)
  /** Visão Produto → ficha do serviço no LayerPanel (aba padrão: Produto quando houver; o domínio volta pelo Voltar). */
  const openServico = (slug: string) =>
    update(
      {
        ...trocarVisao(vs, 'grafo'),
        sel: `svc:${slug}`,
        focus: null,
        lib: null,
        aba: null,
        doc: null,
        sec: null,
        modo: vs.modo === 'completa' ? DEFAULT_MODO : vs.modo,
      },
      true,
    )
  const canFocusInGraph = (id: string) => canFocusId(id) && nodesById.has(id)

  return (
    <div className={`app${vs.doc ? ' reading' : ''}`}>
      <a className="skip-link" href="#conteudo">
        Pular para o conteúdo
      </a>
      <header className="topbar">
        <h1 className="brand-title">AKP Viewer</h1>
        <SearchBox
          query={vs.q}
          tipo={vs.tipo}
          dominio={vs.dominio}
          onChange={(p) =>
            update({
              ...(p.q !== undefined ? { q: p.q } : {}),
              ...(p.tipo !== undefined ? { tipo: p.tipo } : {}),
              ...(p.dominio !== undefined ? { dominio: p.dominio } : {}),
            })
          }
          onPick={pickSearch}
          onIndex={setSearch}
        />
        <nav className="app-nav" aria-label="Telas">
          <button
            type="button"
            className="nav-link"
            aria-current={vs.view === 'grafo' ? 'page' : undefined}
            onClick={() => update(trocarVisao(vs, 'grafo'), true)}
          >
            Grafo
          </button>
          <button
            type="button"
            className="nav-link"
            aria-current={vs.view === 'saude' ? 'page' : undefined}
            onClick={() => update(trocarVisao(vs, 'saude'), true)}
          >
            Saúde{lint ? ` (${healthCount})` : ''}
          </button>
          <button
            type="button"
            className="nav-link"
            aria-current={vs.view === 'produto' ? 'page' : undefined}
            onClick={() => update(trocarVisao(vs, 'produto'), true)}
          >
            Produto
          </button>
        </nav>
      </header>

      {layerModo && (
        <LayerView
          view={view}
          modo={layerModo}
          plat={vs.plat}
          lib={vs.lib}
          hl={vs.hl}
          sel={vs.sel}
          aba={vs.aba}
          off={legendOff}
          canFocus={canFocusInGraph}
          onModo={setModo}
          onPlat={(plat) => update({ plat })}
          onLib={(lib) => update({ lib, sel: null, aba: null })}
          onHighlight={(hl) => update({ hl })}
          onToggleLegend={toggleLegend}
          onAllLegend={() => setLegendOff(new Set())}
          onSelect={(sel) => update({ sel, aba: null })}
          onOpenDoc={(p) => openDoc(p)}
          onEnterFocus={(id) => canFocusInGraph(id) && enterFocus(id)}
          onAba={(aba) => update({ aba })}
        />
      )}

      {vs.view === 'grafo' && !layerModo && (
        <Toolbar
          leading={vs.focus ? null : <ModeSwitch modo={vs.modo} onModo={setModo} />}
          gcpScopes={gcpScopes}
          selectedGcpScope={vs.gcp}
          onGcpScope={(gcp) => update({ gcp, focus: null, sel: null })}
          layoutOptions={layoutOptions}
          selectedLayoutId={vs.focus?.startsWith('layout:') ? vs.focus : ''}
          onSelectLayout={(id) => (id ? enterFocus(id) : vs.focus?.startsWith('layout:') && exitFocus())}
          typeCounts={typeCounts}
          selectedTypes={vs.types}
          onToggleType={toggleType}
          onAllTypes={() => update({ types: new Set(GRAPH_FILTER_TYPES) })}
          flowEdgesOnly={vs.flow}
          onToggleFlowEdges={() => update({ flow: !vs.flow })}
          highlight={vs.hl}
          onHighlight={(hl) => update({ hl })}
          onHighlightNext={highlightNext}
          focusMode={!!vs.focus}
          focusLabel={focusNode?.label ?? vs.focus}
          includeRuntime={vs.runtime}
          onToggleRuntime={() => update({ runtime: !vs.runtime })}
          onExitFocus={exitFocus}
        />
      )}

      {!layerModo && (
      <main className={`main view-${vs.view}`} id="conteudo" tabIndex={-1}>
        {vs.view === 'saude' ? (
          <HealthView lint={lint} loading={lintLoading} onOpen={(p) => openDoc(p)} />
        ) : vs.view === 'produto' ? (
          <DominioView
            view={view}
            dominio={vs.dominio}
            labelOf={labelOf}
            resolveNode={resolveNode}
            onOpenNode={openNode}
            onOpenDoc={(p) => openDoc(p)}
            onDominio={(dominio) => update({ dominio }, true)}
            onServico={openServico}
          />
        ) : (
          <>
            <div className="canvas-wrap">
              <CyGraph
                nodes={canvasNodes}
                edges={canvasEdges}
                hubIds={hubIds}
                selectedId={vs.sel}
                highlighted={highlighted}
                focusId={vs.focus}
                bands={ego?.bands}
                onSelect={(id) => update({ sel: id })}
                onEnterFocus={enterFocus}
                onDraw={onDraw}
              />
              <p className="canvas-stats" aria-live="polite">
                {draw ? `${draw.nodes} nós · ${draw.edges} relações · desenho ${Math.round(draw.ms)} ms` : 'Desenhando…'}
                {vs.hl && ` · ${highlighted.size} destacados`}
                {draw && draw.nodes > 1 && draw.edges === 0 && ' · sem relações com estes filtros'}
              </p>
            </div>
            <DetailPanel
              node={selectedNode}
              docPath={selectedNode ? docPathOf(selectedNode.id) : null}
              documentedBy={panelDocs}
              relations={panelRelations}
              hubIds={hubIds}
              hubConsumers={hubConsumers}
              lint={lint}
              focusServiceId={vs.focus}
              labelOf={labelOf}
              resolveNode={resolveNode}
              onClose={() => update({ sel: null })}
              onNavigate={openNode}
              onOpenDoc={(p) => openDoc(p)}
              onEnterFocus={enterFocus}
            />
          </>
        )}
      </main>
      )}

      {vs.doc && (
        <ReadingDrawer
          path={vs.doc}
          sec={vs.sec}
          lint={lint}
          resolveNode={resolveNode}
          nodeFor={nodeFor}
          relationsFor={relationsFor}
          labelOf={labelOf}
          graphTargetFor={graphTargetFor}
          onClose={closeDoc}
          onOpenNode={openNode}
          onOpenDoc={(p, sec) => update({ doc: p, sec: sec ?? null }, true)}
          onSection={(sec) => update({ sec })}
        />
      )}
    </div>
  )
}
