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

// ---- graph/view.json (v1): visão geral por camada/domínio, gerada pelo build_graph.py ----

export type ViewKind = 'service' | 'terceiro' | 'plataforma' | 'banco' | 'topico' | 'api'
export type ViewCamada = 'frontend' | 'borda' | 'bff' | 'backend' | 'ferramenta'
export type ViewStatus = 'analisado' | 'sem análise'

export interface ViewNode {
  /** Mesmo id de nodes.json. */
  id: string
  label: string
  full: string
  kind: ViewKind
  /** Só service. */
  camada: ViewCamada | null
  camada_fonte: 'explicito' | 'kind' | 'regra' | null
  classe: 'terceiro' | 'interno' | 'plataforma' | null
  classe_fonte: 'explicito' | 'regra' | null
  dono: string | null
  /** Domínio ou "sem-dominio". */
  domain: string
  /** Só service; null nos demais. */
  status: ViewStatus | null
  /** true só para kind plataforma (oculto por padrão). */
  hidden: boolean
  /** Caminho da ficha no corpus; "" quando não há. */
  source: string
  /** Só chaves com valor, na ordem do contrato. */
  meta: Record<string, string>
  /** Só seções com itens. */
  ficha: Record<string, string[]>
}

export interface ViewEdge {
  id: string
  source: string
  target: string
  rel: string
  /** Uma das pontas é plataforma. */
  infra: boolean
}

export interface ViewLib {
  id: string
  label: string
  servicos: string[]
}

export interface ViewAviso {
  tipo: string
  id: string
  [key: string]: unknown
}

export interface ViewStats {
  antes: number
  depois: number
  visiveis_padrao: number
  antes_tipos?: Record<string, number>
  depois_tipos?: Record<string, number>
  camadas?: Record<string, number>
  arestas?: number
  arestas_infra?: number
  grau_max?: { id: string; grau: number } | null
  /** Exceções da regra A6 com motivo (adendo da etapa 1); o viewer só carrega, não desenha. */
  excecoes_a6?: { id: string; grau: number; motivo: string }[]
}

export interface ViewData {
  schema_version: number
  generated_at: string
  nodes: ViewNode[]
  edges: ViewEdge[]
  /** Ordenados; "sem-dominio" fica de fora (o viewer adiciona). */
  domains: string[]
  libs: ViewLib[]
  stats: ViewStats
  avisos: ViewAviso[]
}
