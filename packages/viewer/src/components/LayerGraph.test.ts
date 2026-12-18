import { describe, expect, it } from 'vitest'
import { stylesheet } from './LayerGraph'

type Rule = { selector: string; style: Record<string, unknown> }

describe('LayerGraph: estilo', () => {
  const rules = stylesheet({}) as unknown as Rule[]

  it('destaque da ficha não muda o tamanho do nó (width/height só em nó[c] e cabeçalho)', () => {
    const nodeSizing = rules.filter(
      (r) => !r.selector.startsWith('edge') && ('width' in r.style || 'height' in r.style),
    )
    expect(nodeSizing.map((r) => r.selector)).toEqual(['node[c]', 'node[?isHdr]'])
  })

  it('aresta destacada fica mais grossa e nó destacado ganha borda', () => {
    expect(rules.find((r) => r.selector === 'edge.hl')?.style.width).toBe(2.2)
    expect(rules.find((r) => r.selector === 'node.hl')?.style['border-width']).toBe(3)
  })
})
