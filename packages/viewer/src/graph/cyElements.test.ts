import { describe, expect, it } from 'vitest'
import type { GraphEdge, GraphNode } from '../types'
import { bandPositions, buildElements, countByType, edgeEnds, GRAPH_TYPES } from './cyElements'

const node = (id: string, type: string, label = id): GraphNode =>
  ({ id, type, label, domain: null, source: 'x.md', tags: [], attrs: {} }) as GraphNode
const edge = (id: string, from: string, to: string, type: string): GraphEdge =>
  ({ id, from, to, type, source: 't', confidence: 'validated' }) as GraphEdge

describe('edgeEnds', () => {
  it('inverte consumes para a seta apontar para o consumidor', () => {
    expect(edgeEnds({ from: 'svc:c', to: 'topic:t', type: 'consumes' })).toEqual({ source: 'topic:t', target: 'svc:c' })
  })
  it('mantém publishes (publicador → tópico)', () => {
    expect(edgeEnds({ from: 'svc:p', to: 'topic:t', type: 'publishes' })).toEqual({ source: 'svc:p', target: 'topic:t' })
  })
})

describe('buildElements', () => {
  const nodes = [
    node('svc:a', 'service'),
    node('svc:b', 'service'),
    node('topic:t', 'topic'),
    node('analysis:a', 'analysis'),
    node('document:d', 'document'),
    node('svc:solo', 'service'),
  ]
  const edges = [
    edge('e1', 'svc:a', 'topic:t', 'publishes'),
    edge('e2', 'svc:b', 'topic:t', 'consumes'),
    edge('e3', 'analysis:a', 'svc:a', 'documents'),
    edge('e4', 'svc:a', 'svc:b', 'uses'),
    edge('e5', 'svc:a', 'svc:gone', 'uses'),
  ]
  const els = buildElements(nodes, edges, { majorShare: 0.2 })

  it('deixa análise, documento e arestas documents de fora', () => {
    expect(els.nodes.map((n) => n.data.id)).toEqual(['svc:a', 'svc:b', 'topic:t', 'svc:solo'])
    expect(els.edges.map((e) => e.data.id)).toEqual(['e1', 'e2', 'e4'])
  })

  it('tamanho cresce com o grau e só os mais ligados têm rótulo fixo', () => {
    const a = els.nodes.find((n) => n.data.id === 'svc:a')!.data
    const solo = els.nodes.find((n) => n.data.id === 'svc:solo')!.data
    expect(a.degree).toBe(2)
    expect(a.size).toBeGreaterThan(solo.size)
    expect(a.major).toBe(true)
    expect(solo.major).toBe(false)
  })

  it('hub sempre tem rótulo', () => {
    const withHub = buildElements(nodes, edges, { hubIds: new Set(['svc:solo']) })
    expect(withHub.nodes.find((n) => n.data.id === 'svc:solo')!.data.major).toBe(true)
  })

  it('conta por tipo desenhável', () => {
    expect(Object.fromEntries(countByType(nodes))).toEqual({ service: 3, topic: 1 })
  })
})

describe('GRAPH_TYPES', () => {
  it('tem os 8 tipos da legenda', () => {
    expect(GRAPH_TYPES.map((t) => t.type)).toEqual([
      'service', 'api', 'database', 'topic', 'external_system', 'library', 'concept', 'domain',
    ])
  })
})

describe('bandPositions', () => {
  it('quem chama à esquerda, foco no meio, chamado à direita, runtime abaixo', () => {
    const pos = bandPositions(
      [
        { id: 'upstream', nodeIds: ['u'] },
        { id: 'focus', nodeIds: ['f'] },
        { id: 'downstream', nodeIds: ['d1', 'd2'] },
        { id: 'runtime', nodeIds: ['r', 'hidden'] },
      ],
      new Set(['u', 'f', 'd1', 'd2', 'r']),
    )
    expect(pos.get('u')!.x).toBeLessThan(pos.get('f')!.x)
    expect(pos.get('f')!.x).toBeLessThan(pos.get('d1')!.x)
    expect(pos.get('d1')!.y).not.toBe(pos.get('d2')!.y)
    expect(pos.get('r')!.y).toBeGreaterThan(pos.get('d2')!.y)
    expect(pos.has('hidden')).toBe(false)
  })
})
