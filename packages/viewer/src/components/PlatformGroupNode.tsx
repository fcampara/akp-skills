import { memo } from 'react'
import type { Node, NodeProps } from '@xyflow/react'

export type PlatformGroupData = {
  label: string
  subtitle?: string
  platform: string
}

type GN = Node<PlatformGroupData, 'platformGroup'>

const STYLES: Record<string, { bg: string; border: string; title: string }> = {
  tio: {
    bg: 'rgba(3, 105, 161, 0.08)',
    border: '#0369a1',
    title: '#0c4a6e',
  },
  bk: {
    bg: 'rgba(180, 83, 9, 0.08)',
    border: '#b45309',
    title: '#7c2d12',
  },
  shared: {
    bg: 'rgba(76, 29, 149, 0.06)',
    border: '#6d28d9',
    title: '#4c1d95',
  },
}

function PlatformGroupComponent({ data }: NodeProps<GN>) {
  const theme = STYLES[data.platform] || STYLES.shared
  return (
    <div
      className="platform-group"
      style={{
        background: theme.bg,
        borderColor: theme.border,
        width: '100%',
        height: '100%',
      }}
    >
      <div className="platform-group-head" style={{ color: theme.title, borderBottomColor: theme.border }}>
        <strong>{data.label}</strong>
        {data.subtitle && <span>{data.subtitle}</span>}
      </div>
    </div>
  )
}

export const PlatformGroupNode = memo(PlatformGroupComponent)
