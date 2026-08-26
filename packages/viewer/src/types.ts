/// <reference types="vite/client" />

import type { CatalogEdgeType } from './data/edgeTypes'
import type { NodeType } from './data/nodeTypes'

export type { NodeType }
/** `via` = aresta derivada no viewer (tópico colapsado); não vem do catálogo. */
export type EdgeType = CatalogEdgeType | 'via'

export interface GraphNode {
  id: string
  type: NodeType
  label: string
  domain: string | null
  source: string
  tags: string[]
  attrs: {
    stub?: boolean
    status?: string
    confidence?: string
    aliases?: string[]
    sources?: string[]
    layoutId?: string
    [key: string]: unknown
  }
}

export interface GraphEdge {
  id: string
  from: string
  to: string
  type: EdgeType
  source: string
  confidence: 'validated' | 'inferred' | string
  /** Preenchido quando `type === 'via'` (projeção sem nó de tópico). */
  viaTopic?: string
  viaLabel?: string
}

export interface GraphMeta {
  generated_at: string
  generator: string
  counts: {
    nodes: number
    edges: number
    by_type: Record<string, number>
  }
  note: string
}
