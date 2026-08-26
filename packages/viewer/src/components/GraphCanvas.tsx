import {
  Background,
  Controls,
  MiniMap,
  ReactFlow,
  ReactFlowProvider,
  useEdgesState,
  useNodesState,
  useReactFlow,
  type Edge,
  type NodeTypes,
} from '@xyflow/react'
import '@xyflow/react/dist/style.css'
import { useEffect, useMemo, useState } from 'react'
import type { EgoBand } from '../data/egoGraph'
import type { GraphEdge, GraphNode } from '../types'
import {
  layoutFocusWithElk,
  layoutSemanticWithElk,
  nodeColor,
  toFlowElementsFlat,
  toFlowElementsFocus,
  type FlowNode,
} from '../layout/elkLayout'
import { KnowledgeNode, type KnowledgeNodeData } from './KnowledgeNode'
import { PlatformGroupNode } from './PlatformGroupNode'

const nodeTypes = {
  knowledge: KnowledgeNode,
  platformGroup: PlatformGroupNode,
} as NodeTypes

type EdgeData = {
  fullLabel?: string
  edgeType?: string
}

type Props = {
  graphNodes: GraphNode[]
  graphEdges: GraphEdge[]
  highlighted: Set<string>
  selectedId: string | null
  dimUnrelated?: boolean
  onSelect: (id: string | null) => void
  focusMode?: boolean
  focusServiceId?: string | null
  egoBands?: EgoBand[]
  hubIds?: Set<string>
  onEnterFocus?: (serviceId: string) => void
}

function edgeTouchesNode(edge: Edge, nodeId: string | null): boolean {
  if (!nodeId) return false
  return edge.source === nodeId || edge.target === nodeId
}

function resolveEdgeLabel(edge: Edge, opts: { hoveredId: string | null; selectedId: string | null }): string | undefined {
  const data = edge.data as EdgeData | undefined
  const full = data?.fullLabel ?? (typeof edge.label === 'string' ? edge.label : undefined)
  const isVia = data?.edgeType === 'via'
  if (!isVia) return full
  // via: só no hover da aresta ou quando um extremo está selecionado
  if (opts.hoveredId === edge.id || edgeTouchesNode(edge, opts.selectedId)) return full
  return undefined
}

function CanvasInner({
  graphNodes,
  graphEdges,
  highlighted,
  selectedId,
  dimUnrelated,
  onSelect,
  focusMode = false,
  focusServiceId = null,
  egoBands,
  hubIds,
  onEnterFocus = () => {},
}: Props) {
  const [nodes, setNodes, onNodesChange] = useNodesState<FlowNode>([])
  const [edges, setEdges, onEdgesChange] = useEdgesState<Edge>([])
  const [hoveredEdgeId, setHoveredEdgeId] = useState<string | null>(null)
  const { fitView } = useReactFlow()

  const bandsSignature = useMemo(
    () => egoBands?.map((b) => `${b.id}:${b.nodeIds.join(',')}`).join('|') ?? '',
    [egoBands],
  )

  const signature = useMemo(
    () =>
      `${graphNodes.map((n) => n.id).join(',')}|${graphEdges.map((e) => e.id).join(',')}|${[...highlighted].join(',')}|${dimUnrelated ? '1' : '0'}|${focusMode ? '1' : '0'}|${focusServiceId ?? ''}|${bandsSignature}`,
    [graphNodes, graphEdges, highlighted, dimUnrelated, focusMode, focusServiceId, bandsSignature],
  )

  useEffect(() => {
    let cancelled = false
    void (async () => {
      const useFocusLayout = focusMode && egoBands && hubIds && focusServiceId

      const { nodes: n0, edges: e0 } = useFocusLayout
        ? toFlowElementsFocus(graphNodes, graphEdges, egoBands, {
            focusId: focusServiceId,
            selectedId,
            hubIds,
          })
        : toFlowElementsFlat(graphNodes, graphEdges, highlighted, hubIds ?? new Set())

      const laid = useFocusLayout
        ? await layoutFocusWithElk(n0, e0, egoBands)
        : await layoutSemanticWithElk(n0, e0)

      if (cancelled) return

      const focusIds = highlighted
      setNodes(
        laid.map((n) => {
          if (n.type === 'platformGroup') return n
          const related = useFocusLayout || !dimUnrelated || focusIds.has(n.id)
          return {
            ...n,
            selected: n.id === selectedId,
            style: {
              ...n.style,
              opacity: related ? 1 : 0.22,
            },
          }
        }) as FlowNode[],
      )
      setEdges(
        e0.map((e) => {
          const baseWidth = typeof e.style?.strokeWidth === 'number' ? e.style.strokeWidth : 2
          const labeled = {
            ...e,
            animated: e.animated ?? true,
            style: {
              ...e.style,
              strokeWidth: selectedId ? Math.max(baseWidth, 2.8) : baseWidth,
              opacity: 1,
            },
            zIndex: 5,
          }
          return {
            ...labeled,
            label: resolveEdgeLabel(labeled, { hoveredId: null, selectedId }),
          }
        }),
      )
      requestAnimationFrame(() => fitView({ padding: 0.12, duration: 220 }))
    })()
    return () => {
      cancelled = true
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [signature])

  useEffect(() => {
    setNodes((prev) =>
      prev.map((n) =>
        n.type === 'knowledge' ? { ...n, selected: n.id === selectedId } : n,
      ),
    )
  }, [selectedId, setNodes])

  useEffect(() => {
    setEdges((prev) =>
      prev.map((e) => ({
        ...e,
        label: resolveEdgeLabel(e, { hoveredId: hoveredEdgeId, selectedId }),
        style: {
          ...e.style,
          strokeWidth:
            e.id === hoveredEdgeId || edgeTouchesNode(e, selectedId)
              ? Math.max(typeof e.style?.strokeWidth === 'number' ? e.style.strokeWidth : 2, 2.6)
              : e.style?.strokeWidth,
        },
      })),
    )
  }, [hoveredEdgeId, selectedId, setEdges])

  return (
    <ReactFlow
      nodes={nodes}
      edges={edges}
      onNodesChange={onNodesChange}
      onEdgesChange={onEdgesChange}
      nodeTypes={nodeTypes}
      nodesDraggable={focusMode}
      nodesConnectable={false}
      elementsSelectable
      onNodeClick={(_, n) => {
        if (n.type === 'platformGroup') return
        onSelect(n.id)
      }}
      onNodeDoubleClick={(_, n) => {
        if (
          n.id.startsWith('svc:') ||
          n.id.startsWith('layout:') ||
          n.id.startsWith('db:') ||
          n.id.startsWith('topic:')
        ) {
          onEnterFocus(n.id)
        }
      }}
      onEdgeMouseEnter={(_, edge) => setHoveredEdgeId(edge.id)}
      onEdgeMouseLeave={() => setHoveredEdgeId(null)}
      onPaneClick={() => {
        onSelect(null)
      }}
      fitView
      minZoom={0.15}
      maxZoom={1.8}
      proOptions={{ hideAttribution: true }}
    >
      <Background gap={18} color="#e2e8f0" />
      <Controls showInteractive={false} />
      <MiniMap
        nodeColor={(n) => {
          if (n.type === 'platformGroup') return '#94a3b8'
          return nodeColor(String((n.data as KnowledgeNodeData | undefined)?.nodeType || ''))
        }}
        maskColor="rgba(15, 23, 42, 0.08)"
      />
    </ReactFlow>
  )
}

export function GraphCanvas(props: Props) {
  return (
    <div className="canvas-wrap">
      <ReactFlowProvider>
        <CanvasInner {...props} />
      </ReactFlowProvider>
    </div>
  )
}
