import type { GraphEdge, GraphNode } from '../types'

export type EgoBandId = 'upstream' | 'focus' | 'downstream' | 'runtime'
export type EgoBand = { id: EgoBandId; nodeIds: string[] }
export type EgoGraphResult = {
  nodes: GraphNode[]
  edges: GraphEdge[]
  bands: EgoBand[]
  hubsCut: string[]
}

const RUNTIME = new Set(['uses', 'depends_on', 'integrates_with'])

function emptyBands(): EgoBand[] {
  return [
    { id: 'upstream', nodeIds: [] },
    { id: 'focus', nodeIds: [] },
    { id: 'downstream', nodeIds: [] },
    { id: 'runtime', nodeIds: [] },
  ]
}

function canPublish(id: string): boolean {
  return id.startsWith('svc:') || id.startsWith('api:')
}

function finalizeEgo(args: {
  nodeById: Map<string, GraphNode>
  collectedEdges: GraphEdge[]
  focusIds: string[]
  upstreamIds: string[]
  downstreamIds: string[]
  runtimeIds: string[]
  hubsCut: string[]
}): EgoGraphResult {
  const focusSet = new Set(args.focusIds)
  const upstreamBand = args.upstreamIds.filter((id) => !focusSet.has(id))
  const upstreamSet = new Set(upstreamBand)
  const downstreamBand = args.downstreamIds.filter(
    (id) => !focusSet.has(id) && !upstreamSet.has(id),
  )
  const downstreamSet = new Set(downstreamBand)
  const runtimeBand = args.runtimeIds.filter(
    (id) => !focusSet.has(id) && !upstreamSet.has(id) && !downstreamSet.has(id),
  )

  const bands: EgoBand[] = [
    { id: 'upstream', nodeIds: upstreamBand },
    { id: 'focus', nodeIds: args.focusIds },
    { id: 'downstream', nodeIds: downstreamBand },
    { id: 'runtime', nodeIds: runtimeBand },
  ]

  const nodeIdSet = new Set([
    ...upstreamBand,
    ...args.focusIds,
    ...downstreamBand,
    ...runtimeBand,
  ])
  const resultNodes = [...upstreamBand, ...args.focusIds, ...downstreamBand, ...runtimeBand]
    .map((id) => args.nodeById.get(id)!)
    .filter(Boolean)

  const resultEdges = args.collectedEdges.filter(
    (edge) => nodeIdSet.has(edge.from) && nodeIdSet.has(edge.to),
  )

  return { nodes: resultNodes, edges: resultEdges, bands, hubsCut: args.hubsCut }
}

function expandMessageDownstream(args: {
  validEdges: GraphEdge[]
  hubIds: Set<string>
  startId: string
  seedIds: string[]
  collectEdge: (edge: GraphEdge) => void
  addUnique: (list: string[], id: string) => void
  downstreamIds: string[]
  hubsCut: string[]
}): void {
  const visited = new Set<string>([args.startId, ...args.seedIds])
  const queue: string[] = [...args.seedIds]

  while (queue.length > 0) {
    const id = queue.shift()!
    if (canPublish(id)) {
      for (const edge of args.validEdges) {
        if (edge.from !== id || edge.type !== 'publishes') continue
        args.collectEdge(edge)
        const topicId = edge.to
        if (id !== args.startId && !id.startsWith('api:')) {
          args.addUnique(args.downstreamIds, id)
        }
        args.addUnique(args.downstreamIds, topicId)

        if (args.hubIds.has(topicId)) {
          if (!args.hubsCut.includes(topicId)) args.hubsCut.push(topicId)
          visited.add(topicId)
        } else if (!visited.has(topicId)) {
          visited.add(topicId)
          queue.push(topicId)
        }
      }
    } else if (id.startsWith('topic:') && !args.hubIds.has(id)) {
      for (const edge of args.validEdges) {
        if (edge.to !== id || edge.type !== 'consumes') continue
        args.collectEdge(edge)
        const svcId = edge.from
        args.addUnique(args.downstreamIds, svcId)
        if (!visited.has(svcId)) {
          visited.add(svcId)
          queue.push(svcId)
        }
      }
    }
  }
}

function attachRuntimeDb(args: {
  validEdges: GraphEdge[]
  includeRuntime: boolean
  collectEdge: (edge: GraphEdge) => void
  addUnique: (list: string[], id: string) => void
  focusIds: string[]
  upstreamIds: string[]
  downstreamIds: string[]
  runtimeIds: string[]
}): void {
  if (!args.includeRuntime) return
  const preRuntime = new Set([
    ...args.focusIds,
    ...args.upstreamIds,
    ...args.downstreamIds,
  ])
  for (const fromId of args.focusIds) {
    for (const edge of args.validEdges) {
      if (edge.from !== fromId || !RUNTIME.has(edge.type)) continue
      args.collectEdge(edge)
      if (!preRuntime.has(edge.to)) args.addUnique(args.runtimeIds, edge.to)
    }
  }
  const svcSeeds = [
    ...args.focusIds,
    ...args.upstreamIds,
    ...args.downstreamIds,
    ...args.runtimeIds,
  ].filter((id) => id.startsWith('svc:'))
  for (const svcId of svcSeeds) {
    for (const edge of args.validEdges) {
      if (edge.from !== svcId || edge.type !== 'uses') continue
      if (!edge.to.startsWith('db:')) continue
      args.collectEdge(edge)
      if (!preRuntime.has(edge.to) && !args.runtimeIds.includes(edge.to)) {
        args.addUnique(args.runtimeIds, edge.to)
      }
    }
  }
}

/** Focus a partir de um database: serviços/APIs com `uses` → este DB. */
function buildDatabaseEgoGraph(
  startId: string,
  nodeById: Map<string, GraphNode>,
  validEdges: GraphEdge[],
): EgoGraphResult {
  const collectedEdgeIds = new Set<string>()
  const collectedEdges: GraphEdge[] = []
  const collectEdge = (edge: GraphEdge) => {
    if (!collectedEdgeIds.has(edge.id)) {
      collectedEdgeIds.add(edge.id)
      collectedEdges.push(edge)
    }
  }
  const addUnique = (list: string[], id: string) => {
    if (!list.includes(id)) list.push(id)
  }

  const focusIds = [startId]
  const upstreamIds: string[] = []

  for (const edge of validEdges) {
    if (edge.type !== 'uses' || edge.to !== startId) continue
    if (!edge.from.startsWith('svc:') && !edge.from.startsWith('api:')) continue
    collectEdge(edge)
    addUnique(upstreamIds, edge.from)
  }

  return finalizeEgo({
    nodeById,
    collectedEdges,
    focusIds,
    upstreamIds,
    downstreamIds: [],
    runtimeIds: [],
    hubsCut: [],
  })
}

/** Focus a partir de um topic: quem `publishes` (upstream) e quem `consumes` (downstream). */
function buildTopicEgoGraph(
  startId: string,
  nodeById: Map<string, GraphNode>,
  validEdges: GraphEdge[],
): EgoGraphResult {
  const collectedEdgeIds = new Set<string>()
  const collectedEdges: GraphEdge[] = []
  const collectEdge = (edge: GraphEdge) => {
    if (!collectedEdgeIds.has(edge.id)) {
      collectedEdgeIds.add(edge.id)
      collectedEdges.push(edge)
    }
  }
  const addUnique = (list: string[], id: string) => {
    if (!list.includes(id)) list.push(id)
  }

  const focusIds = [startId]
  const upstreamIds: string[] = []
  const downstreamIds: string[] = []

  for (const edge of validEdges) {
    if (edge.to !== startId) continue
    if (edge.type === 'publishes') {
      collectEdge(edge)
      addUnique(upstreamIds, edge.from)
    } else if (edge.type === 'consumes') {
      collectEdge(edge)
      addUnique(downstreamIds, edge.from)
    }
  }

  return finalizeEgo({
    nodeById,
    collectedEdges,
    focusIds,
    upstreamIds,
    downstreamIds,
    runtimeIds: [],
    hubsCut: [],
  })
}

/** Focus a partir de um layout TIO/CSD: seeds do fluxo TB (+ vínculo visual layout→tópico). */
function buildLayoutEgoGraph(
  startId: string,
  nodeById: Map<string, GraphNode>,
  validEdges: GraphEdge[],
  opts: { hubIds: Set<string>; includeRuntime: boolean },
): EgoGraphResult {
  const collectedEdgeIds = new Set<string>()
  const collectedEdges: GraphEdge[] = []
  const collectEdge = (edge: GraphEdge) => {
    if (!collectedEdgeIds.has(edge.id)) {
      collectedEdgeIds.add(edge.id)
      collectedEdges.push(edge)
    }
  }
  const addUnique = (list: string[], id: string) => {
    if (!list.includes(id)) list.push(id)
  }

  const focusIds = [startId]
  const upstreamIds: string[] = []
  const downstreamIds: string[] = []
  const runtimeIds: string[] = []
  const hubsCut: string[] = []
  const seedIds: string[] = []

  function seedTarget(id: string) {
    if (id.startsWith('topic:') || canPublish(id)) {
      addUnique(downstreamIds, id)
      addUnique(seedIds, id)
    }
  }

  /** Layout não publica: aresta de vínculo para o canvas (concept some no filtro de tipos). */
  function bindLayoutToTopic(topicId: string) {
    if (!topicId.startsWith('topic:')) return
    collectEdge({
      id: `e:${startId}->${topicId}:processes`,
      from: startId,
      to: topicId,
      type: 'processes',
      source: 'viewer:layout-focus',
      confidence: 'inferred',
    })
    seedTarget(topicId)
  }

  // layout → topic|svc (processes) — se existir no catálogo
  for (const edge of validEdges) {
    if (edge.from !== startId || edge.type !== 'processes') continue
    collectEdge(edge)
    seedTarget(edge.to)
  }

  // tópico que referencia o layout (queues.md / ficha do topic)
  for (const edge of validEdges) {
    if (edge.to !== startId || edge.type !== 'references') continue
    if (!edge.from.startsWith('topic:')) continue
    bindLayoutToTopic(edge.from)
  }

  // conceito que referencia o layout → seus processes (tópico/svc do fluxo TB/CSD)
  for (const edge of validEdges) {
    if (edge.to !== startId) continue
    if (edge.type !== 'references' && edge.type !== 'processes') continue
    if (!edge.from.startsWith('concept:')) continue
    collectEdge(edge)
    addUnique(upstreamIds, edge.from)
    for (const pe of validEdges) {
      if (pe.from !== edge.from || pe.type !== 'processes') continue
      collectEdge(pe)
      seedTarget(pe.to)
      if (pe.to.startsWith('topic:')) bindLayoutToTopic(pe.to)
    }
  }

  expandMessageDownstream({
    validEdges,
    hubIds: opts.hubIds,
    startId,
    seedIds,
    collectEdge,
    addUnique,
    downstreamIds,
    hubsCut,
  })

  attachRuntimeDb({
    validEdges,
    includeRuntime: opts.includeRuntime,
    collectEdge,
    addUnique,
    focusIds,
    upstreamIds,
    downstreamIds,
    runtimeIds,
  })

  return finalizeEgo({
    nodeById,
    collectedEdges,
    focusIds,
    upstreamIds,
    downstreamIds,
    runtimeIds,
    hubsCut,
  })
}

export function buildEgoGraph(
  startId: string,
  nodes: GraphNode[],
  edges: GraphEdge[],
  opts: { hubIds: Set<string>; includeRuntime: boolean },
): EgoGraphResult {
  const nodeById = new Map(nodes.map((n) => [n.id, n]))
  const validEdges = edges.filter((edge) => {
    if (nodeById.has(edge.from) && nodeById.has(edge.to)) return true
    if (import.meta.env?.DEV) {
      console.warn(`buildEgoGraph: ignoring edge ${edge.id} with missing endpoint`)
    }
    return false
  })

  if (startId.startsWith('layout:')) {
    return buildLayoutEgoGraph(startId, nodeById, validEdges, opts)
  }

  if (startId.startsWith('db:')) {
    return buildDatabaseEgoGraph(startId, nodeById, validEdges)
  }

  if (startId.startsWith('topic:')) {
    return buildTopicEgoGraph(startId, nodeById, validEdges)
  }

  if (!startId.startsWith('svc:') && !startId.startsWith('api:')) {
    return { nodes: [], edges: [], bands: emptyBands(), hubsCut: [] }
  }

  const collectedEdgeIds = new Set<string>()
  const collectedEdges: GraphEdge[] = []

  function collectEdge(edge: GraphEdge) {
    if (!collectedEdgeIds.has(edge.id)) {
      collectedEdgeIds.add(edge.id)
      collectedEdges.push(edge)
    }
  }

  const upstreamIds: string[] = []
  const focusIds = [startId]
  const downstreamIds: string[] = []
  const runtimeIds: string[] = []
  const hubsCut: string[] = []

  function addUnique(list: string[], id: string) {
    if (!list.includes(id)) list.push(id)
  }

  // APIs owned by focus: superfície HTTP que o front consome (fluxo passa por aqui)
  for (const edge of validEdges) {
    if (edge.from === startId && edge.type === 'owns' && edge.to.startsWith('api:')) {
      addUnique(focusIds, edge.to)
      collectEdge(edge)
    }
  }

  // Front/gateway → fachada HTTP (`integrates_with` api:)
  for (const edge of validEdges) {
    if (edge.from !== startId || edge.type !== 'integrates_with') continue
    if (!edge.to.startsWith('api:')) continue
    addUnique(focusIds, edge.to)
    collectEdge(edge)
  }

  // Focus na API: quem chama (MFE / publica-root)
  if (startId.startsWith('api:')) {
    for (const edge of validEdges) {
      if (edge.to !== startId || edge.type !== 'integrates_with') continue
      addUnique(upstreamIds, edge.from)
      collectEdge(edge)
    }
    for (const edge of validEdges) {
      if (edge.to !== startId || edge.type !== 'owns') continue
      addUnique(upstreamIds, edge.from)
      collectEdge(edge)
    }
  }

  // Upstream: consumes from focus svc + publishers of those topics
  for (const edge of validEdges) {
    if (edge.from === startId && edge.type === 'consumes') {
      addUnique(upstreamIds, edge.to)
      collectEdge(edge)
      for (const pub of validEdges) {
        if (pub.type === 'publishes' && pub.to === edge.to) {
          addUnique(upstreamIds, pub.from)
          collectEdge(pub)
        }
      }
    }
  }

  expandMessageDownstream({
    validEdges,
    hubIds: opts.hubIds,
    startId,
    seedIds: [...focusIds],
    collectEdge,
    addUnique,
    downstreamIds,
    hubsCut,
  })

  attachRuntimeDb({
    validEdges,
    includeRuntime: opts.includeRuntime,
    collectEdge,
    addUnique,
    focusIds,
    upstreamIds,
    downstreamIds,
    runtimeIds,
  })

  return finalizeEgo({
    nodeById,
    collectedEdges,
    focusIds,
    upstreamIds,
    downstreamIds,
    runtimeIds,
    hubsCut,
  })
}
