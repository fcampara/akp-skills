import { describe, expect, it } from 'vitest'
import { buildEgoGraph } from './egoGraph'
import { resolveHubIds } from './hubs'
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

const ASYNC = 'svc:settlement-event-async'
const IN_TOPIC = 'topic:settlement-event-async.update-unit-price.topic'
const OUT_HUB = 'topic:async-output.topic'
const PUBLISHER = 'svc:settlement-event'
const OTHER_CONSUMER = 'svc:tio-response-receiver'
const DB = 'db:book-ledger'
const LIB = 'lib:lib-app-setup'
const EXP = 'svc:expiration'

const nodes: GraphNode[] = [
  n({ id: ASYNC, type: 'service', label: 'settlement-event-async' }),
  n({ id: IN_TOPIC, type: 'topic', label: 'settlement-event-async.update-unit-price' }),
  n({ id: OUT_HUB, type: 'topic', label: 'async-output' }),
  n({ id: PUBLISHER, type: 'service', label: 'settlement-event' }),
  n({ id: OTHER_CONSUMER, type: 'service', label: 'tio-response-receiver' }),
  n({ id: DB, type: 'database', label: 'bk-depositaria-database' }),
  n({ id: LIB, type: 'library', label: 'lib-app-setup' }),
  n({ id: EXP, type: 'service', label: 'expiration' }),
]

const edges: GraphEdge[] = [
  e('e1', ASYNC, IN_TOPIC, 'consumes'),
  e('e2', PUBLISHER, IN_TOPIC, 'publishes'),
  e('e3', ASYNC, OUT_HUB, 'publishes'),
  e('e4', OTHER_CONSUMER, OUT_HUB, 'consumes'),
  e('e5', ASYNC, DB, 'uses'),
  e('e6', ASYNC, LIB, 'uses'),
  e('e7', ASYNC, PUBLISHER, 'depends_on'),
  e('e8', ASYNC, EXP, 'integrates_with'),
]

const hubs = new Set([OUT_HUB])

describe('buildEgoGraph', () => {
  it('âncora: upstream + hub sink + runtime; não expande consumidores do hub', () => {
    const g = buildEgoGraph(ASYNC, nodes, edges, { hubIds: hubs, includeRuntime: true })
    const ids = new Set(g.nodes.map((x) => x.id))

    expect(ids.has(ASYNC)).toBe(true)
    expect(ids.has(IN_TOPIC)).toBe(true)
    expect(ids.has(PUBLISHER)).toBe(true)
    expect(ids.has(OUT_HUB)).toBe(true)
    expect(ids.has(OTHER_CONSUMER)).toBe(false)

    expect(ids.has(DB)).toBe(true)
    expect(ids.has(LIB)).toBe(true)
    expect(ids.has(EXP)).toBe(true)

    expect(g.hubsCut).toContain(OUT_HUB)

    const bandOf = (id: string) => g.bands.find((b) => b.nodeIds.includes(id))?.id
    expect(bandOf(IN_TOPIC)).toBe('upstream')
    expect(bandOf(PUBLISHER)).toBe('upstream')
    expect(bandOf(ASYNC)).toBe('focus')
    expect(bandOf(OUT_HUB)).toBe('downstream')
    expect(bandOf(DB)).toBe('runtime')
    // depends_on do publisher: já está em upstream → não duplicar em runtime
    expect(bandOf(PUBLISHER)).not.toBe('runtime')
  })

  it('resolveHubIds do grafo corta o fan-out igual ao set injetado', () => {
    const withAttr = nodes.map((x) =>
      x.id === OUT_HUB ? { ...x, attrs: { ...x.attrs, hub: true } } : x,
    )
    const hubIds = resolveHubIds(withAttr)
    const g = buildEgoGraph(ASYNC, withAttr, edges, { hubIds, includeRuntime: true })
    const ids = new Set(g.nodes.map((x) => x.id))
    expect(ids.has(OUT_HUB)).toBe(true)
    expect(ids.has(OTHER_CONSUMER)).toBe(false)
    expect(g.hubsCut).toContain(OUT_HUB)
  })

  it('includeRuntime false omite faixa runtime', () => {
    const g = buildEgoGraph(ASYNC, nodes, edges, { hubIds: hubs, includeRuntime: false })
    expect(g.bands.find((b) => b.id === 'runtime')?.nodeIds ?? []).toEqual([])
    expect(g.nodes.some((x) => x.id === DB)).toBe(false)
  })

  it('startId sem ego (ex. lib) retorna vazio', () => {
    const g = buildEgoGraph(LIB, nodes, edges, { hubIds: hubs, includeRuntime: true })
    expect(g.nodes.map((x) => x.id)).toEqual([])
    expect(g.edges).toEqual([])
  })

  it('topic focus: publishers upstream + consumers downstream', () => {
    const g = buildEgoGraph(IN_TOPIC, nodes, edges, { hubIds: hubs, includeRuntime: false })
    const ids = new Set(g.nodes.map((x) => x.id))
    const bandOf = (id: string) => g.bands.find((b) => b.nodeIds.includes(id))?.id

    expect(bandOf(IN_TOPIC)).toBe('focus')
    expect(bandOf(PUBLISHER)).toBe('upstream')
    expect(bandOf(ASYNC)).toBe('downstream')
    expect(ids.has(OTHER_CONSUMER)).toBe(false)
    expect(ids.has(OUT_HUB)).toBe(false)
    expect(g.edges.filter((x) => x.type === 'publishes')).toHaveLength(1)
    expect(g.edges.filter((x) => x.type === 'consumes')).toHaveLength(1)
  })

  it('database focus: lista svc/api com uses→db', () => {
    const db = 'db:book-ledger'
    const a = 'svc:expiration'
    const b = 'svc:issue-async'
    const otherDb = 'db:queue-ledger'
    const otherSvc = 'svc:update-unit-price'
    const dbNodes: GraphNode[] = [
      n({ id: db, type: 'database', label: 'bk', domain: 'settlement' }),
      n({ id: a, type: 'service', label: 'expiration', domain: 'settlement' }),
      n({ id: b, type: 'service', label: 'issue-async', domain: 'issue' }),
      n({ id: otherDb, type: 'database', label: 'tio', domain: 'tio' }),
      n({ id: otherSvc, type: 'service', label: 'uup', domain: 'pu' }),
    ]
    const dbEdges: GraphEdge[] = [
      e('u1', a, db, 'uses'),
      e('u2', b, db, 'uses'),
      e('u3', otherSvc, otherDb, 'uses'),
    ]
    const g = buildEgoGraph(db, dbNodes, dbEdges, {
      hubIds: new Set(),
      includeRuntime: true,
    })
    const ids = new Set(g.nodes.map((x) => x.id))
    const bandOf = (id: string) => g.bands.find((b) => b.nodeIds.includes(id))?.id

    expect(bandOf(db)).toBe('focus')
    expect(ids.has(a)).toBe(true)
    expect(ids.has(b)).toBe(true)
    expect(ids.has(otherSvc)).toBe(false)
    expect(ids.has(otherDb)).toBe(false)
    expect(g.edges.filter((x) => x.type === 'uses')).toHaveLength(2)
  })

  it('layout focus: conceito → tópico → consumidor + vínculo layout→tópico', () => {
    const layout = 'layout:TB001'
    const concept = 'concept:CERC-TB001'
    const topic = 'topic:issue.topic'
    const issue = 'svc:issue'
    const issueAsync = 'svc:issue-async'
    const layoutNodes: GraphNode[] = [
      n({ id: layout, type: 'layout', label: 'CERC-TB001', domain: 'platform' }),
      n({ id: concept, type: 'concept', label: 'TB001', domain: 'issue' }),
      n({ id: topic, type: 'topic', label: 'issue', domain: 'issue' }),
      n({ id: issue, type: 'service', label: 'issue', domain: 'issue' }),
      n({ id: issueAsync, type: 'service', label: 'issue-async', domain: 'issue' }),
    ]
    const layoutEdges: GraphEdge[] = [
      e('r1', concept, layout, 'references'),
      e('p1', concept, topic, 'processes'),
      e('p2', concept, issue, 'processes'),
      e('c1', issue, topic, 'consumes'),
      e('pub1', issue, 'topic:issue-async.topic', 'publishes'),
      e('c2', issueAsync, 'topic:issue-async.topic', 'consumes'),
    ]
    layoutNodes.push(
      n({
        id: 'topic:issue-async.topic',
        type: 'topic',
        label: 'issue-async',
        domain: 'issue',
      }),
    )

    const g = buildEgoGraph(layout, layoutNodes, layoutEdges, {
      hubIds: new Set(),
      includeRuntime: false,
    })
    const ids = new Set(g.nodes.map((x) => x.id))
    const bandOf = (id: string) => g.bands.find((b) => b.nodeIds.includes(id))?.id

    expect(bandOf(layout)).toBe('focus')
    expect(bandOf(concept)).toBe('upstream')
    expect(ids.has(topic)).toBe(true)
    expect(ids.has(issue)).toBe(true)
    expect(ids.has(issueAsync)).toBe(true)
    expect(
      g.edges.some((x) => x.from === layout && x.to === topic && x.type === 'processes'),
    ).toBe(true)
    expect(g.edges.some((x) => x.from === layout && x.type === 'publishes')).toBe(false)
  })

  it('layout focus: topic references layout (sem concept) semeia o fluxo', () => {
    const layout = 'layout:CERC-TB013'
    const topic = 'topic:backing-portfolio.add-or-remove.topic'
    const svc = 'svc:backing-portfolio'
    const nodes: GraphNode[] = [
      n({ id: layout, type: 'layout', label: 'CERC-TB013', domain: 'tio' }),
      n({ id: topic, type: 'topic', label: 'backing-portfolio', domain: 'tio' }),
      n({ id: svc, type: 'service', label: 'backing-portfolio', domain: 'tio' }),
    ]
    const edges: GraphEdge[] = [
      e('ref', topic, layout, 'references'),
      e('c1', svc, topic, 'consumes'),
    ]
    const g = buildEgoGraph(layout, nodes, edges, {
      hubIds: new Set(),
      includeRuntime: false,
    })
    expect(g.nodes.map((x) => x.id).sort()).toEqual([layout, svc, topic].sort())
    expect(
      g.edges.some((x) => x.from === layout && x.to === topic && x.type === 'processes'),
    ).toBe(true)
  })

  it('facade: owns→api no focus; publishes/integrates saem da api', () => {
    const svc = 'svc:publica-transaction-io-front'
    const api = 'api:upload-arquivo-api-v2'
    const topic = 'topic:tio.gatekeeper.sys.copied-files.v0'
    const gate = 'svc:tio-gate-collector-api'
    const facadeNodes: GraphNode[] = [
      n({ id: svc, type: 'service', label: 'publica-transaction-io-front', domain: 'publica' }),
      n({ id: api, type: 'api', label: 'upload-arquivo-api-v2', domain: 'publica' }),
      n({ id: topic, type: 'topic', label: 'copied-files', domain: 'tio' }),
      n({ id: gate, type: 'service', label: 'tio-gate-collector-api', domain: 'tio' }),
    ]
    const facadeEdges: GraphEdge[] = [
      e('o1', svc, api, 'owns'),
      e('p1', api, topic, 'publishes'),
      e('i1', api, gate, 'integrates_with'),
    ]
    const g = buildEgoGraph(svc, facadeNodes, facadeEdges, {
      hubIds: new Set(),
      includeRuntime: true,
    })
    const bandOf = (id: string) => g.bands.find((b) => b.nodeIds.includes(id))?.id
    expect(bandOf(svc)).toBe('focus')
    expect(bandOf(api)).toBe('focus')
    expect(bandOf(topic)).toBe('downstream')
    expect(bandOf(gate)).toBe('runtime')
    expect(g.edges.some((x) => x.type === 'owns' && x.to === api)).toBe(true)
    expect(g.edges.some((x) => x.type === 'publishes' && x.from === api)).toBe(true)
  })

  it('MFE integrates_with api: entra no focus e expande publishes→topic→consumer', () => {
    const mfe = 'svc:portal-front'
    const api = 'api:http-proxy'
    const topic = 'topic:get-registries.topic'
    const worker = 'svc:get-registries'
    const mfeNodes: GraphNode[] = [
      n({ id: mfe, type: 'service', label: 'gestops-depositaria', domain: 'publica' }),
      n({ id: api, type: 'api', label: 'depositaria HTTP', domain: 'tio' }),
      n({ id: topic, type: 'topic', label: 'get-registries', domain: 'gestop' }),
      n({ id: worker, type: 'service', label: 'get-registries', domain: 'gestop' }),
    ]
    const mfeEdges: GraphEdge[] = [
      e('i1', mfe, api, 'integrates_with'),
      e('p1', api, topic, 'publishes'),
      e('c1', worker, topic, 'consumes'),
    ]
    const g = buildEgoGraph(mfe, mfeNodes, mfeEdges, {
      hubIds: new Set(),
      includeRuntime: false,
    })
    const ids = new Set(g.nodes.map((x) => x.id))
    expect(ids.has(mfe)).toBe(true)
    expect(ids.has(api)).toBe(true)
    expect(ids.has(topic)).toBe(true)
    expect(ids.has(worker)).toBe(true)
    expect(g.edges.some((x) => x.from === mfe && x.to === api)).toBe(true)
  })

  it('puxa uses→db de svc em runtime (depends_on) e do focus', () => {
    const sync = 'svc:backing-portfolio'
    const asyncSvc = 'svc:backing-portfolio-async'
    const tioDb = 'db:queue-ledger'
    const bkDb = 'db:book-ledger'
    const inTopic = 'topic:backing-portfolio-async.add-or-remove.topic'
    const nodesBp: GraphNode[] = [
      n({ id: sync, type: 'service', label: 'backing-portfolio', domain: 'backing-portfolio' }),
      n({ id: asyncSvc, type: 'service', label: 'backing-portfolio-async', domain: 'backing-portfolio' }),
      n({ id: tioDb, type: 'database', label: 'tio-db', domain: 'tio' }),
      n({ id: bkDb, type: 'database', label: 'bk-db', domain: 'settlement' }),
      n({ id: inTopic, type: 'topic', label: 'bp-async', domain: 'backing-portfolio' }),
    ]
    const edgesBp: GraphEdge[] = [
      e('c1', asyncSvc, inTopic, 'consumes'),
      e('p1', sync, inTopic, 'publishes'),
      e('d1', asyncSvc, sync, 'depends_on'),
      e('u1', asyncSvc, bkDb, 'uses'),
      e('u2', sync, tioDb, 'uses'),
    ]
    const g = buildEgoGraph(asyncSvc, nodesBp, edgesBp, {
      hubIds: new Set(),
      includeRuntime: true,
    })
    const ids = new Set(g.nodes.map((x) => x.id))
    expect(ids.has(bkDb)).toBe(true)
    expect(ids.has(tioDb)).toBe(true)
    expect(ids.has(sync)).toBe(true)
  })
})
