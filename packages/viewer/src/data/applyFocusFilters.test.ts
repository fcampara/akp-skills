import { describe, expect, it } from 'vitest'
import { applyFocusFilters } from './applyFocusFilters'
import type { EgoGraphResult } from './egoGraph'
import type { GraphEdge, GraphNode } from '../types'

function n(partial: Partial<GraphNode> & Pick<GraphNode, 'id' | 'type' | 'label'>): GraphNode {
  return {
    domain: 'settlement',
    source: 'test.md',
    tags: [],
    attrs: {},
    ...partial,
  }
}

function e(
  id: string,
  from: string,
  to: string,
  type: GraphEdge['type'],
): GraphEdge {
  return { id, from, to, type, source: 'test.md', confidence: 'validated' }
}

const FOCUS = 'svc:expiration'
const TOPIC = 'topic:expiration.asset.update.topic'
const DB = 'db:book-ledger'
const FEEDER = 'svc:expiration-feeder'

const ego: EgoGraphResult = {
  nodes: [
    n({ id: TOPIC, type: 'topic', label: 'asset.update' }),
    n({ id: FOCUS, type: 'service', label: 'expiration' }),
    n({ id: FEEDER, type: 'service', label: 'expiration-feeder' }),
    n({ id: DB, type: 'database', label: 'bk' }),
  ],
  edges: [
    e('c1', FOCUS, TOPIC, 'consumes'),
    e('p1', FEEDER, TOPIC, 'publishes'),
    e('u1', FOCUS, DB, 'uses'),
    e('i1', FOCUS, FEEDER, 'integrates_with'),
  ],
  bands: [
    { id: 'upstream', nodeIds: [TOPIC, FEEDER] },
    { id: 'focus', nodeIds: [FOCUS] },
    { id: 'downstream', nodeIds: [] },
    { id: 'runtime', nodeIds: [DB, FEEDER] },
  ],
  hubsCut: [],
}

describe('applyFocusFilters', () => {
  it('remove database quando tipo não está selecionado', () => {
    const g = applyFocusFilters(ego, {
      types: new Set(['service', 'topic', 'layout']),
      focusId: FOCUS,
      flowEdgesOnly: false,
    })
    expect(g.nodes.map((x) => x.id)).not.toContain(DB)
    expect(g.edges.some((x) => x.type === 'uses')).toBe(false)
    expect(g.nodes.some((x) => x.id === FOCUS)).toBe(true)
    expect(g.bands.find((b) => b.id === 'runtime')?.nodeIds).not.toContain(DB)
  })

  it('remove topics e sintetiza aresta via publisher→consumer', () => {
    const g = applyFocusFilters(ego, {
      types: new Set(['service', 'database']),
      focusId: FOCUS,
      flowEdgesOnly: false,
      hubIds: new Set(),
    })
    expect(g.nodes.map((x) => x.id)).not.toContain(TOPIC)
    expect(g.edges.some((x) => x.to === TOPIC || x.from === TOPIC)).toBe(false)
    expect(g.edges.some((x) => x.type === 'via' && x.from === FEEDER && x.to === FOCUS)).toBe(
      true,
    )
    expect(g.nodes.some((x) => x.id === FOCUS)).toBe(true)
    expect(g.nodes.some((x) => x.id === DB)).toBe(true)
  })

  it('com topics ocultos, hub permanece como nó (não vira via em massa)', () => {
    const HUB = 'topic:async-output.topic'
    const OTHER = 'svc:other-consumer'
    const hubEgo: EgoGraphResult = {
      nodes: [
        n({ id: FOCUS, type: 'service', label: 'expiration' }),
        n({ id: HUB, type: 'topic', label: 'async-output' }),
        n({ id: OTHER, type: 'service', label: 'other' }),
      ],
      edges: [
        e('p-hub', FOCUS, HUB, 'publishes'),
        e('c-hub', OTHER, HUB, 'consumes'),
      ],
      bands: [
        { id: 'upstream', nodeIds: [] },
        { id: 'focus', nodeIds: [FOCUS] },
        { id: 'downstream', nodeIds: [HUB, OTHER] },
        { id: 'runtime', nodeIds: [] },
      ],
      hubsCut: [HUB],
    }
    const g = applyFocusFilters(hubEgo, {
      types: new Set(['service']),
      focusId: FOCUS,
      flowEdgesOnly: true,
      hubIds: new Set([HUB]),
    })
    expect(g.nodes.some((x) => x.id === HUB)).toBe(true)
    expect(g.edges.some((x) => x.type === 'publishes' && x.to === HUB)).toBe(true)
    expect(g.edges.some((x) => x.type === 'via')).toBe(false)
  })

  it('flowEdgesOnly oculta integrates_with mas mantém uses→db se database visível', () => {
    const g = applyFocusFilters(ego, {
      types: new Set(['service', 'topic', 'database']),
      focusId: FOCUS,
      flowEdgesOnly: true,
    })
    expect(g.edges.some((x) => x.type === 'integrates_with')).toBe(false)
    expect(g.edges.some((x) => x.type === 'consumes')).toBe(true)
    expect(g.edges.some((x) => x.type === 'uses' && x.to === DB)).toBe(true)
    expect(g.nodes.some((x) => x.id === DB)).toBe(true)
  })

  it('flowEdgesOnly mantém integrates_with quando um extremo é api:', () => {
    const API = 'api:http-proxy'
    const MFE = 'svc:portal-front'
    const apiEgo: EgoGraphResult = {
      nodes: [
        n({ id: MFE, type: 'service', label: 'mfe', domain: 'publica' }),
        n({ id: API, type: 'api', label: 'proxy http', domain: 'tio' }),
        n({ id: FOCUS, type: 'service', label: 'expiration' }),
      ],
      edges: [
        e('i-api', MFE, API, 'integrates_with'),
        e('i-svc', FOCUS, FEEDER, 'integrates_with'),
      ],
      bands: [
        { id: 'upstream', nodeIds: [] },
        { id: 'focus', nodeIds: [MFE, API] },
        { id: 'downstream', nodeIds: [] },
        { id: 'runtime', nodeIds: [] },
      ],
      hubsCut: [],
    }
    const g = applyFocusFilters(apiEgo, {
      types: new Set(['service', 'api']),
      focusId: MFE,
      flowEdgesOnly: true,
    })
    expect(g.edges.some((x) => x.from === MFE && x.to === API)).toBe(true)
  })

  it('com chip database + só fluxo, desenha uses (não deixa DB órfão)', () => {
    const g = applyFocusFilters(ego, {
      types: new Set(['service', 'topic', 'layout', 'database']),
      focusId: FOCUS,
      flowEdgesOnly: true,
    })
    expect(g.nodes.some((x) => x.id === DB)).toBe(true)
    expect(g.edges.some((x) => x.from === FOCUS && x.to === DB && x.type === 'uses')).toBe(true)
  })

  it('preserva focusId mesmo se service filtrado (âncora)', () => {
    const g = applyFocusFilters(ego, {
      types: new Set(['topic']),
      focusId: FOCUS,
      flowEdgesOnly: false,
    })
    expect(g.nodes.some((x) => x.id === FOCUS)).toBe(true)
    expect(g.nodes.some((x) => x.id === TOPIC)).toBe(true)
    expect(g.nodes.some((x) => x.id === FEEDER)).toBe(false)
  })
})
