import cytoscape, { type Core, type StylesheetJson } from 'cytoscape'
import fcose from 'cytoscape-fcose'
import { useEffect, useMemo, useRef, useState } from 'react'
import type { EgoBand } from '../data/egoGraph'
import { bandPositions, buildElements, GRAPH_TYPES } from '../graph/cyElements'
import type { GraphEdge, GraphNode } from '../types'

cytoscape.use(fcose)

const REDUCED_MOTION_QUERY = '(prefers-reduced-motion: reduce)'

/** true quando o sistema pede menos movimento; acompanha mudanças. */
export function usePrefersReducedMotion(): boolean {
  const [reduced, setReduced] = useState(
    () => typeof window !== 'undefined' && !!window.matchMedia?.(REDUCED_MOTION_QUERY).matches,
  )
  useEffect(() => {
    if (typeof window === 'undefined' || !window.matchMedia) return
    const mq = window.matchMedia(REDUCED_MOTION_QUERY)
    const onChange = () => setReduced(mq.matches)
    mq.addEventListener('change', onChange)
    return () => mq.removeEventListener('change', onChange)
  }, [])
  return reduced
}

/** Zoom a partir do qual todos os nomes aparecem. */
const LABEL_ZOOM = 1.15

type Palette = Record<string, string>

function readPalette(el: Element): Palette {
  const css = getComputedStyle(el)
  const v = (name: string) => css.getPropertyValue(name).trim()
  const p: Palette = {
    canvasBg: v('--canvas-bg'),
    label: v('--canvas-label'),
    outline: v('--canvas-label-outline'),
    edge: v('--edge-neutral'),
    edgeStrong: v('--edge-strong'),
    ring: v('--node-ring'),
    hit: v('--hit'),
    other: v('--type-other'),
    layout: v('--type-layout'),
    // O cytoscape recusa famílias entre aspas: fica só com as de uma palavra.
    font: v('--font').split(',').map((f) => f.trim()).filter((f) => /^[\w-]+$/.test(f)).join(', ') || 'sans-serif',
  }
  for (const t of GRAPH_TYPES) p[`type:${t.type}`] = v(`--type-${t.type}`)
  return p
}

function stylesheet(p: Palette): StylesheetJson {
  return [
    {
      selector: 'node',
      style: {
        width: 'data(size)',
        height: 'data(size)',
        'background-color': (ele: cytoscape.NodeSingular) =>
          p[`type:${ele.data('type')}`] || (ele.data('type') === 'layout' ? p.layout : p.other),
        'border-width': 0,
        label: 'data(label)',
        color: p.label,
        'font-family': p.font,
        'font-size': 12,
        'text-valign': 'bottom',
        'text-margin-y': 4,
        'text-outline-color': p.outline,
        'text-outline-width': 2,
        'text-opacity': 0,
        'min-zoomed-font-size': 7,
        'overlay-opacity': 0,
      },
    },
    { selector: 'node.major, node.hover, node.near, node.zoomed, node.focus', style: { 'text-opacity': 1 } },
    { selector: 'node.hit', style: { 'border-width': 3, 'border-color': p.hit, 'text-opacity': 1 } },
    { selector: 'node.focus', style: { 'border-width': 3, 'border-color': p.ring } },
    { selector: 'node.sel', style: { 'border-width': 4, 'border-color': p.ring, 'text-opacity': 1, 'font-weight': 'bold' } },
    {
      selector: 'edge',
      style: {
        width: 1,
        'line-color': p.edge,
        'curve-style': 'straight',
        'target-arrow-shape': 'none',
        opacity: 0.7,
        'overlay-opacity': 0,
      },
    },
    {
      selector: 'edge.sel-edge',
      style: {
        width: 2,
        'line-color': p.edgeStrong,
        'target-arrow-color': p.edgeStrong,
        'target-arrow-shape': 'triangle',
        'arrow-scale': 1,
        opacity: 1,
      },
    },
    { selector: '.faded', style: { opacity: 0.08, 'text-opacity': 0 } },
  ]
}

const FOCUSABLE = ['svc:', 'layout:', 'db:', 'topic:']
export const canFocusId = (id: string) => FOCUSABLE.some((p) => id.startsWith(p))

export type DrawInfo = { ms: number; nodes: number; edges: number }

type Props = {
  nodes: GraphNode[]
  edges: GraphEdge[]
  hubIds: ReadonlySet<string>
  selectedId: string | null
  highlighted: ReadonlySet<string>
  focusId: string | null
  bands?: EgoBand[]
  onSelect: (id: string | null) => void
  onEnterFocus: (id: string) => void
  onDraw?: (info: DrawInfo) => void
}

export function CyGraph({
  nodes,
  edges,
  hubIds,
  selectedId,
  highlighted,
  focusId,
  bands,
  onSelect,
  onEnterFocus,
  onDraw,
}: Props) {
  const ref = useRef<HTMLDivElement>(null)
  const cyRef = useRef<Core | null>(null)
  const reducedMotion = usePrefersReducedMotion()
  const handlers = useRef({ onSelect, onEnterFocus, onDraw })
  handlers.current = { onSelect, onEnterFocus, onDraw }

  // Instância única.
  useEffect(() => {
    const el = ref.current
    if (!el) return
    const cy = cytoscape({
      container: el,
      style: stylesheet(readPalette(el)),
      minZoom: 0.08,
      maxZoom: 4,
      boxSelectionEnabled: false,
      selectionType: 'single',
    })
    cyRef.current = cy
    const syncZoomLabels = () => {
      const zoomed = cy.zoom() >= LABEL_ZOOM
      cy.batch(() => {
        if (zoomed) cy.nodes().addClass('zoomed')
        else cy.nodes().removeClass('zoomed')
      })
    }
    cy.on('zoom', syncZoomLabels)
    cy.on('layoutstop', syncZoomLabels)
    cy.on('mouseover', 'node', (e) => e.target.addClass('hover'))
    cy.on('mouseout', 'node', (e) => e.target.removeClass('hover'))
    cy.on('tap', 'node', (e) => handlers.current.onSelect(e.target.id()))
    cy.on('tap', (e) => {
      if (e.target === cy) handlers.current.onSelect(null)
    })
    cy.on('dbltap', 'node', (e) => {
      const id = e.target.id()
      if (canFocusId(id)) handlers.current.onEnterFocus(id)
    })
    const ro = new ResizeObserver(() => cy.resize())
    ro.observe(el)
    return () => {
      ro.disconnect()
      cy.destroy()
      cyRef.current = null
    }
  }, [])

  const elements = useMemo(
    () => buildElements(nodes, edges, { hubIds, alwaysLabel: focusId ? new Set([focusId]) : undefined }),
    [nodes, edges, hubIds, focusId],
  )
  const bandsKey = bands?.map((b) => `${b.id}:${b.nodeIds.join(',')}`).join('|') ?? ''

  // Elementos + layout.
  useEffect(() => {
    const cy = cyRef.current
    if (!cy) return
    const t0 = performance.now()
    cy.batch(() => {
      cy.elements().remove()
      cy.add([
        ...elements.nodes.map((n) => ({ group: 'nodes' as const, data: n.data, classes: n.data.major ? 'major' : '' })),
        ...elements.edges.map((e) => ({ group: 'edges' as const, data: e.data })),
      ])
    })
    const done = () =>
      handlers.current.onDraw?.({ ms: performance.now() - t0, nodes: elements.nodes.length, edges: elements.edges.length })
    if (!elements.nodes.length) {
      done()
      return
    }
    let layout: cytoscape.Layouts
    if (focusId && bands) {
      const pos = bandPositions(bands, new Set(elements.nodes.map((n) => n.data.id)))
      layout = cy.layout({
        name: 'preset',
        positions: (node: cytoscape.NodeSingular) => pos.get(node.id()) ?? { x: 0, y: 0 },
        fit: true,
        padding: 48,
        animate: false,
      } as cytoscape.LayoutOptions)
    } else {
      layout = cy.layout({
        name: 'fcose',
        quality: 'default',
        randomize: true,
        animate: false,
        fit: true,
        padding: 32,
        packComponents: true,
        nodeSeparation: 70,
        nodeRepulsion: () => 7000,
        idealEdgeLength: () => 70,
        gravity: 0.3,
      } as unknown as cytoscape.LayoutOptions)
    }
    layout.one('layoutstop', done)
    layout.run()
    return () => {
      layout.stop()
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [elements, bandsKey])

  // Seleção, destaque e foco.
  useEffect(() => {
    const cy = cyRef.current
    if (!cy) return
    cy.batch(() => {
      cy.elements().removeClass('faded near sel sel-edge hit focus')
      for (const id of highlighted) cy.$id(id).addClass('hit')
      if (focusId) cy.$id(focusId).addClass('focus')
      const sel = selectedId ? cy.$id(selectedId) : cy.collection()
      if (sel.nonempty()) {
        const hood = sel.closedNeighborhood()
        cy.elements().not(hood).addClass('faded')
        hood.nodes().addClass('near')
        sel.addClass('sel')
        sel.connectedEdges().addClass('sel-edge')
      }
    })
    const sel = selectedId ? cy.$id(selectedId) : null
    if (sel?.nonempty()) {
      const bb = sel.renderedBoundingBox()
      const outside = bb.x2 < 0 || bb.y2 < 0 || bb.x1 > cy.width() || bb.y1 > cy.height()
      if (outside) {
        if (reducedMotion) cy.center(sel)
        else cy.animate({ center: { eles: sel }, duration: 250 })
      }
    }
  }, [selectedId, highlighted, focusId, elements, reducedMotion])

  return (
    <div
      ref={ref}
      className="cy-canvas"
      role="img"
      aria-label={`Grafo com ${elements.nodes.length} nós e ${elements.edges.length} relações. Use a pesquisa (Ctrl+K) para escolher um nó pelo teclado.`}
    />
  )
}
