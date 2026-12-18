// Relações de um nó, com direção e nome legível (painel e leitura).
import type { GraphEdge } from '../types'

const OUT_LABEL: Record<string, string> = {
  uses: 'usa',
  integrates_with: 'integra com',
  belongs_to: 'pertence a',
  references: 'referencia',
  contains: 'contém',
  owns: 'é dono de',
  supersedes: 'substitui',
  consumes: 'consome',
  depends_on: 'depende de',
  publishes: 'publica em',
  processes: 'processa',
  documents: 'documenta',
  via: 'via',
}

const IN_LABEL: Record<string, string> = {
  uses: 'é usado por',
  integrates_with: 'recebe integração de',
  belongs_to: 'contém',
  references: 'é referenciado por',
  contains: 'está em',
  owns: 'pertence a',
  supersedes: 'substituído por',
  consumes: 'consumido por',
  depends_on: 'é dependência de',
  publishes: 'recebe de',
  processes: 'processado por',
  documents: 'documentado por',
  via: 'via',
}

export type Relation = { edge: GraphEdge; other: string; dir: 'out' | 'in'; label: string }

export function relationLabel(type: string, dir: 'out' | 'in'): string {
  return (dir === 'out' ? OUT_LABEL : IN_LABEL)[type] ?? type
}

/** Todas as relações do nó (saída primeiro), sem repetir o mesmo par tipo+vizinho. */
export function relationsOf(id: string, edges: GraphEdge[]): Relation[] {
  const seen = new Set<string>()
  const out: Relation[] = []
  const add = (edge: GraphEdge, other: string, dir: 'out' | 'in') => {
    const key = `${dir}:${edge.type}:${other}`
    if (seen.has(key) || other === id) return
    seen.add(key)
    out.push({ edge, other, dir, label: relationLabel(edge.type, dir) })
  }
  for (const e of edges) if (e.from === id) add(e, e.to, 'out')
  for (const e of edges) if (e.to === id) add(e, e.from, 'in')
  return out
}
