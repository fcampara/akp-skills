import cytoscape, { type Core, type StylesheetJson } from 'cytoscape'
import fcose from 'cytoscape-fcose'
import { useEffect, useRef } from 'react'
import { COLUMN_COLOR_VAR, VIEW_COLUMNS, type ViewElements, type ViewMode } from '../graph/viewElements'
import { canFocusId, usePrefersReducedMotion, type DrawInfo } from './CyGraph'

cytoscape.use(fcose)

type Palette = Record<string, string>

function readPalette(el: Element): Palette {
  const css = getComputedStyle(el)
  const v = (name: string) => css.getPropertyValue(name).trim()
  const p: Palette = {
    label: v('--canvas-label'),
    outline: v('--canvas-label-outline'),
    edge: v('--edge-neutral'),
    hit: v('--hit'),
    ring: v('--node-ring'),
    stubLine: v('--view-stub-line'),
    domainBg: v('--view-domain-bg'),
    domainLine: v('--view-domain-line'),
    domainLabel: v('--view-domain-label'),
    header: v('--view-header'),
    font: v('--font').split(',').map((f) => f.trim()).filter((f) => /^[\w-]+$/.test(f)).join(', ') || 'sans-serif',
  }
  for (const c of VIEW_COLUMNS) p[`c:${c}`] = v(COLUMN_COLOR_VAR[c])
  return p
}

/** Estilo do modelo aprovado: cor por camada/classe, forma por coluna, "sem análise" tracejado. */
export function stylesheet(p: Palette): StylesheetJson {
  return [
    {
      selector: 'node',
      style: {
        label: 'data(label)',
        color: p.label,
        'font-family': p.font,
        'font-size': 13,
        'background-color': p['c:plataforma'],
        'text-valign': 'bottom',
        'text-margin-y': 4,
        'text-outline-color': p.outline,
        'text-outline-width': 2,
        'min-zoomed-font-size': 3,
        'text-wrap': 'ellipsis',
        'text-max-width': '175px',
        'overlay-opacity': 0,
      },
    },
    {
      selector: 'node[c]',
      style: {
        'background-color': (ele: cytoscape.NodeSingular) => p[`c:${ele.data('c')}`] || p['c:plataforma'],
        width: 'data(size)',
        height: 'data(size)',
      },
    },
    { selector: 'node[c="frontend"]', style: { shape: 'round-rectangle' } },
    { selector: 'node[c="bff"]', style: { shape: 'hexagon' } },
    { selector: 'node[c="borda"]', style: { shape: 'diamond' } },
    { selector: 'node[c="ferramenta"]', style: { shape: 'tag' } },
    { selector: 'node[c="banco"]', style: { shape: 'barrel' } },
    { selector: 'node[c="topico"]', style: { shape: 'rhomboid' } },
    { selector: 'node[c="api"]', style: { shape: 'round-tag' } },
    { selector: 'node[c="plataforma"]', style: { shape: 'rectangle', opacity: 0.7 } },
    {
      selector: 'node[stub=1]',
      style: { 'background-opacity': 0.15, 'border-width': 2, 'border-style': 'dashed', 'border-color': p.stubLine },
    },
    {
      selector: 'node[?isDomain]',
      style: {
        'background-color': p.domainBg,
        'background-opacity': 0.55,
        'border-color': p.domainLine,
        'border-width': 1,
        shape: 'round-rectangle',
        'text-valign': 'top',
        'text-halign': 'center',
        color: p.domainLabel,
        'font-size': 16,
        'font-weight': 'bold',
        padding: '18px',
      },
    },
    {
      selector: 'node[?isHdr]',
      style: {
        'background-opacity': 0,
        width: 1,
        height: 1,
        color: p.header,
        'font-size': 20,
        'font-weight': 'bold',
        'text-valign': 'top',
        events: 'no',
      },
    },
    {
      selector: 'edge',
      style: {
        width: 1.2,
        'line-color': p.edge,
        'target-arrow-color': p.edge,
        'target-arrow-shape': 'triangle',
        'arrow-scale': 0.7,
        'curve-style': 'bezier',
        opacity: 0.55,
        'overlay-opacity': 0,
      },
    },
    { selector: 'edge[?infra]', style: { 'line-style': 'dashed', opacity: 0.3 } },
    { selector: '.dim', style: { opacity: 0.08 } },
    // Só a aresta ganha `width` no destaque: em nó, `width` é o tamanho e o achataria.
    {
      selector: 'edge.hl',
      style: { opacity: 1, 'line-color': p.hit, 'target-arrow-color': p.hit, width: 2.2, 'z-index': 9 },
    },
    { selector: 'node.hl', style: { opacity: 1, 'z-index': 9, 'border-width': 3, 'border-color': p.hit, 'border-style': 'solid' } },
    { selector: 'node.sel', style: { 'border-width': 4, 'border-color': p.ring, 'font-weight': 'bold' } },
  ]
}

type Props = {
  mode: ViewMode
  elements: ViewElements
  selectedId: string | null
  /** Nós a destacar sem seleção ("Quem usa a lib" ou busca); null = nada destacado. */
  emphasis: ReadonlySet<string> | null
  onSelect: (id: string | null) => void
  onEnterFocus: (id: string) => void
  onDraw?: (info: DrawInfo) => void
}

const isGroupNode = (n: cytoscape.NodeSingular) => !!(n.data('isDomain') || n.data('isHdr'))

/** Grafo da visão geral (view.json): Por camada (preset) ou Por domínio (compound + fcose). */
export function LayerGraph({ mode, elements, selectedId, emphasis, onSelect, onEnterFocus, onDraw }: Props) {
  const ref = useRef<HTMLDivElement>(null)
  const cyRef = useRef<Core | null>(null)
  const reducedMotion = usePrefersReducedMotion()
  const handlers = useRef({ onSelect, onEnterFocus, onDraw })
  handlers.current = { onSelect, onEnterFocus, onDraw }

  useEffect(() => {
    const el = ref.current
    if (!el) return
    const cy = cytoscape({
      container: el,
      style: stylesheet(readPalette(el)),
      minZoom: 0.05,
      maxZoom: 4,
      boxSelectionEnabled: false,
      selectionType: 'single',
    })
    cyRef.current = cy
    cy.on('tap', 'node', (e) => {
      if (!isGroupNode(e.target)) handlers.current.onSelect(e.target.id())
    })
    cy.on('tap', (e) => {
      if (e.target === cy) handlers.current.onSelect(null)
    })
    cy.on('dbltap', 'node', (e) => {
      const id = e.target.id()
      if (!isGroupNode(e.target) && canFocusId(id)) handlers.current.onEnterFocus(id)
    })
    const ro = new ResizeObserver(() => cy.resize())
    ro.observe(el)
    return () => {
      ro.disconnect()
      cy.destroy()
      cyRef.current = null
    }
  }, [])

  // Elementos + layout.
  useEffect(() => {
    const cy = cyRef.current
    if (!cy) return
    const t0 = performance.now()
    cy.batch(() => {
      cy.elements().remove()
      cy.add([
        ...elements.nodes.map((n) => ({ group: 'nodes' as const, data: n.data })),
        ...elements.edges.map((e) => ({ group: 'edges' as const, data: e.data })),
      ])
    })
    const drawn = elements.nodes.filter((n) => !('isHdr' in n.data) && !('isDomain' in n.data)).length
    const done = () => handlers.current.onDraw?.({ ms: performance.now() - t0, nodes: drawn, edges: elements.edges.length })
    if (!elements.nodes.length) {
      done()
      return
    }
    const pos = elements.positions
    const layout =
      mode === 'camadas' && pos
        ? cy.layout({
            name: 'preset',
            positions: (node: cytoscape.NodeSingular) => pos.get(node.id()) ?? { x: 0, y: 0 },
            fit: true,
            padding: 30,
            animate: false,
          } as cytoscape.LayoutOptions)
        : cy.layout({
            name: 'fcose',
            animate: false,
            randomize: true,
            fit: true,
            padding: 30,
            nodeRepulsion: () => 9000,
            idealEdgeLength: () => 90,
            nestingFactor: 0.6,
            gravity: 0.3,
          } as unknown as cytoscape.LayoutOptions)
    layout.one('layoutstop', done)
    layout.run()
    return () => {
      layout.stop()
    }
  }, [elements, mode])

  // Seleção (vizinhança), lib e busca destacam; o resto esmaece.
  useEffect(() => {
    const cy = cyRef.current
    if (!cy) return
    const real = cy.nodes().filter((n) => !isGroupNode(n))
    cy.batch(() => {
      cy.elements().removeClass('dim hl sel')
      const sel = selectedId ? cy.$id(selectedId) : cy.collection()
      let focus: cytoscape.CollectionReturnValue | null = null
      if (sel.nonempty()) focus = sel.closedNeighborhood()
      else if (emphasis) focus = real.filter((n) => emphasis.has(n.id()))
      if (focus) {
        real.union(cy.edges()).addClass('dim')
        focus.removeClass('dim').addClass('hl')
      }
      sel.addClass('sel')
    })
    const sel = selectedId ? cy.$id(selectedId) : null
    if (sel?.nonempty()) {
      const eles = sel.closedNeighborhood()
      if (reducedMotion) cy.fit(eles, 90)
      else cy.animate({ fit: { eles, padding: 90 }, duration: 300 })
    }
  }, [selectedId, emphasis, elements, reducedMotion])

  const summary =
    mode === 'camadas'
      ? elements.columns.map((c) => `${c.title} (${c.nodeIds.length})`).join(', ')
      : elements.domains.map((d) => `${d.domain} (${d.nodeIds.length})`).join(', ')
  return (
    <div
      ref={ref}
      className="cy-canvas"
      role="img"
      aria-label={`${mode === 'camadas' ? 'Grafo por camada. Colunas' : 'Grafo por domínio. Caixas'}: ${summary}. Use a pesquisa (Ctrl+K) para escolher um nó pelo teclado.`}
    />
  )
}
