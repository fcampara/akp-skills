import { memo } from 'react'
import { Handle, Position, type Node, type NodeProps } from '@xyflow/react'
import { nodeColor } from '../layout/elkLayout'
import type { GraphNode } from '../types'

export type KnowledgeNodeData = {
  label: string
  nodeType: string
  domain: string | null
  stub?: boolean
  confidence?: string
  highlighted?: boolean
  hub?: boolean
  source: string
  stack?: string[]
  raw: GraphNode
}

type KN = Node<KnowledgeNodeData, 'knowledge'>

/** Chips genéricos de engine ≠ aresta de DB — não confundir com o nó db:*. */
const STACK_NOISE = new Set([
  'spanner',
  'postgres',
  'postgresql',
  'mysql',
  'mongodb',
  'redis',
  'elasticsearch',
])

function visibleStack(stack: string[] | undefined): string[] {
  return (stack || [])
    .filter((s) => !STACK_NOISE.has(s.trim().toLowerCase()))
    .slice(0, 3)
}

function TypeGlyph({ nodeType }: { nodeType: string }) {
  if (nodeType === 'database') {
    return (
      <svg className="k-glyph" viewBox="0 0 24 24" aria-hidden>
        <ellipse cx="12" cy="6" rx="8" ry="3.2" fill="currentColor" opacity="0.95" />
        <path
          d="M4 6v9c0 1.8 3.6 3.2 8 3.2s8-1.4 8-3.2V6"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.6"
        />
        <path d="M4 11c0 1.8 3.6 3.2 8 3.2s8-1.4 8-3.2" fill="none" stroke="currentColor" strokeWidth="1.6" />
      </svg>
    )
  }
  if (nodeType === 'topic') {
    return (
      <svg className="k-glyph" viewBox="0 0 24 24" aria-hidden>
        <path
          d="M4 8h11l5 4-5 4H4V8z"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.7"
          strokeLinejoin="round"
        />
      </svg>
    )
  }
  if (nodeType === 'service') {
    return (
      <svg className="k-glyph" viewBox="0 0 24 24" aria-hidden>
        <rect x="4" y="5" width="16" height="14" rx="2" fill="none" stroke="currentColor" strokeWidth="1.7" />
        <path d="M8 9h8M8 12h8M8 15h5" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
      </svg>
    )
  }
  return null
}

function KnowledgeNodeComponent({ data, selected }: NodeProps<KN>) {
  const bg = nodeColor(data.nodeType)
  const stack = visibleStack(data.stack)
  const shapeClass =
    data.nodeType === 'database'
      ? 'shape-db'
      : data.nodeType === 'topic'
        ? 'shape-topic'
        : data.nodeType === 'service'
          ? 'shape-svc'
          : ''

  return (
    <div
      className={`k-node ${shapeClass} ${selected ? 'selected' : ''} ${data.highlighted ? 'hit' : ''} ${data.stub ? 'stub' : ''} ${data.hub ? 'hub' : ''}`}
      style={{ borderColor: bg }}
    >
      <Handle type="target" position={Position.Left} />
      <div className="k-node-type" style={{ background: bg }}>
        <TypeGlyph nodeType={data.nodeType} />
        <span>
          {data.hub ? 'HUB · ' : ''}
          {data.nodeType}
        </span>
      </div>
      <div className="k-node-label">{data.label}</div>
      {data.domain && <div className="k-node-dom">{data.domain}</div>}
      {stack.length > 0 && (
        <div className="k-node-stack">
          {stack.map((s) => (
            <span key={s} className="stack-chip">
              {s}
            </span>
          ))}
        </div>
      )}
      <Handle type="source" position={Position.Right} />
    </div>
  )
}

export const KnowledgeNode = memo(KnowledgeNodeComponent)
