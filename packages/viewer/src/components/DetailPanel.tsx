import { useEffect, useMemo, useState } from 'react'
import type { GraphEdge, GraphNode } from '../types'
import { loadMarkdown } from '../data/markdown'
import { allEdges, allNodes, isInventoryFlowEdge } from '../data/graph'

type Props = {
  node: GraphNode | null
  onClose: () => void
  onNavigate: (id: string) => void
  flowEdgesOnly?: boolean
  hubIds?: Set<string>
  focusServiceId?: string | null
}

const RUNTIME_EDGE_TYPES = new Set(['uses', 'depends_on', 'integrates_with'])

function connectionsOf(id: string, flowOnly: boolean): { out: GraphEdge[]; inn: GraphEdge[] } {
  const edges = flowOnly
    ? allEdges.filter((e) => isInventoryFlowEdge(e))
    : allEdges.filter((e) => e.type !== 'belongs_to')
  return {
    out: edges.filter((e) => e.from === id),
    inn: edges.filter((e) => e.to === id),
  }
}

function labelOf(id: string): string {
  return allNodes.find((n) => n.id === id)?.label || id
}

type DepRow = { edge: GraphEdge; targetId: string; sub?: string }

function buildDependencies(nodeId: string): {
  entrada: DepRow[]
  saida: DepRow[]
  runtime: DepRow[]
  apis: DepRow[]
} {
  const entrada: DepRow[] = []
  const seenEntrada = new Set<string>()

  for (const e of allEdges.filter((x) => x.from === nodeId && x.type === 'consumes')) {
    const key = `${e.type}:${e.to}`
    if (!seenEntrada.has(key)) {
      seenEntrada.add(key)
      entrada.push({ edge: e, targetId: e.to, sub: 'consome' })
    }
    for (const pub of allEdges.filter((x) => x.to === e.to && x.type === 'publishes')) {
      const pubKey = `publishes:${pub.from}:${e.to}`
      if (!seenEntrada.has(pubKey)) {
        seenEntrada.add(pubKey)
        entrada.push({ edge: pub, targetId: pub.from, sub: `publica em ${labelOf(e.to)}` })
      }
    }
  }

  const apis = allEdges
    .filter((e) => e.from === nodeId && e.type === 'owns' && e.to.startsWith('api:'))
    .map((e) => ({ edge: e, targetId: e.to, sub: 'front consome' }))

  const ownedApiIds = new Set(apis.map((a) => a.targetId))

  const saidaDirect = allEdges
    .filter((e) => e.from === nodeId && e.type === 'publishes')
    .map((e) => ({ edge: e, targetId: e.to }))

  // Facade: publish/integração saem do api:* owned — agregar na ficha do svc
  const saidaViaApi = allEdges
    .filter((e) => ownedApiIds.has(e.from) && e.type === 'publishes')
    .map((e) => ({
      edge: e,
      targetId: e.to,
      sub: `via ${labelOf(e.from)}`,
    }))

  const saida = [...saidaDirect, ...saidaViaApi]

  const runtimeDirect = allEdges
    .filter((e) => e.from === nodeId && RUNTIME_EDGE_TYPES.has(e.type))
    .map((e) => ({ edge: e, targetId: e.to }))

  const runtimeViaApi = allEdges
    .filter((e) => ownedApiIds.has(e.from) && RUNTIME_EDGE_TYPES.has(e.type))
    .map((e) => ({
      edge: e,
      targetId: e.to,
      sub: `via ${labelOf(e.from)}`,
    }))

  const runtime = [...runtimeDirect, ...runtimeViaApi]

  return { entrada, saida, runtime, apis }
}

function DepSubsection({
  title,
  rows,
  hubIds,
  onNavigate,
}: {
  title: string
  rows: DepRow[]
  hubIds: Set<string>
  onNavigate: (id: string) => void
}) {
  if (!rows.length) return null
  return (
    <>
      <h4 className="dep-sub">{title}</h4>
      {rows.map(({ edge, targetId, sub }) => (
        <button
          key={`${title}-${edge.id}-${targetId}`}
          type="button"
          className="conn-row"
          onClick={() => onNavigate(targetId)}
        >
          <span className="rel">{edge.type}</span>
          <span className="arrow">→</span>
          <span>
            {labelOf(targetId)}
            {hubIds.has(targetId) && <span className="hub-badge">HUB</span>}
            {sub && <span className="muted"> ({sub})</span>}
          </span>
          <code className="muted">{targetId}</code>
        </button>
      ))}
    </>
  )
}

export function DetailPanel({
  node,
  onClose,
  onNavigate,
  flowEdgesOnly = true,
  hubIds = new Set<string>(),
  focusServiceId = null,
}: Props) {
  const [md, setMd] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)
  const links = useMemo(
    () => (node ? connectionsOf(node.id, flowEdgesOnly) : { out: [], inn: [] }),
    [node, flowEdgesOnly],
  )

  const dependencies = useMemo(
    () =>
      node
        ? buildDependencies(node.id)
        : { entrada: [], saida: [], runtime: [], apis: [] },
    [node],
  )

  const hubConsumers = useMemo(() => {
    if (!node || !hubIds.has(node.id)) return []
    return allEdges.filter((e) => e.to === node.id && e.type === 'consumes')
  }, [node, hubIds])

  const showDependencies =
    node !== null &&
    (node.type === 'service' ||
      node.type === 'layout' ||
      node.type === 'database' ||
      node.type === 'topic' ||
      focusServiceId !== null)

  const nextSteps = useMemo(() => {
    if (!node) return []
    if (node.id.startsWith('topic:')) {
      return links.inn.filter((e) => e.type === 'consumes')
    }
    const owns = allEdges.filter(
      (e) => e.from === node.id && e.type === 'owns' && e.to.startsWith('api:'),
    )
    if (owns.length) return owns
    return allEdges.filter(
      (e) =>
        e.from === node.id && (e.type === 'publishes' || e.type === 'depends_on'),
    )
  }, [node, links])

  useEffect(() => {
    if (!node) {
      setMd(null)
      return
    }
    let cancelled = false
    setLoading(true)
    loadMarkdown(node.source).then((text) => {
      if (!cancelled) {
        setMd(text)
        setLoading(false)
      }
    })
    return () => {
      cancelled = true
    }
  }, [node])

  if (!node) {
    return (
      <aside className="panel empty">
        <p>
          Clique <strong>serviço</strong>, <strong>tópico</strong> ou <strong>database</strong> no
          canvas; layouts pelo select <strong>Layout</strong> na barra.
        </p>
        <p className="muted">
          Tópico = quem publica/consome. Database = quem usa. Layout = fluxo do TB/CSD (fora do
          inventário para não poluir).
        </p>
        <p className="muted">
          Ex. TB001:{' '}
          <code>
            CERC-TB001 → issue.topic → issue → issue-async.topic → issue-async → async-output
          </code>
        </p>
      </aside>
    )
  }

  const a = node.attrs || {}
  const body = md
    ? md.replace(/^---[\s\S]*?---\n*/, '')
    : loading
      ? 'Carregando…'
      : `(sem markdown local)\nFonte declarada: ${node.source}`

  const hasDeps =
    dependencies.entrada.length > 0 ||
    dependencies.saida.length > 0 ||
    dependencies.runtime.length > 0 ||
    dependencies.apis.length > 0

  return (
    <aside className="panel">
      <header className="panel-head">
        <div>
          <div className="panel-type">{node.type}</div>
          <h2>{node.label}</h2>
          <code className="panel-id">{node.id}</code>
        </div>
        <button type="button" className="btn ghost" onClick={onClose} aria-label="Fechar">
          ×
        </button>
      </header>

      {showDependencies && (
        <section className="conn">
          <h3>Dependências</h3>
          {!hasDeps && (
            <p className="muted">Sem dependências registradas neste grafo.</p>
          )}
          <DepSubsection
            title="APIs (front consome)"
            rows={dependencies.apis}
            hubIds={hubIds}
            onNavigate={onNavigate}
          />
          <DepSubsection
            title="Entrada"
            rows={dependencies.entrada}
            hubIds={hubIds}
            onNavigate={onNavigate}
          />
          <DepSubsection
            title="Saída"
            rows={dependencies.saida}
            hubIds={hubIds}
            onNavigate={onNavigate}
          />
          <DepSubsection
            title="Runtime"
            rows={dependencies.runtime}
            hubIds={hubIds}
            onNavigate={onNavigate}
          />
        </section>
      )}

      {hubConsumers.length > 0 && (
        <section className="conn">
          <h3>Consumidores do hub (não expandidos no canvas)</h3>
          {hubConsumers.map((e) => (
            <button
              key={e.id}
              type="button"
              className="conn-row"
              onClick={() => onNavigate(e.from)}
            >
              <span className="rel">{e.type}</span>
              <span className="arrow">←</span>
              <span>{labelOf(e.from)}</span>
              <code className="muted">{e.from}</code>
            </button>
          ))}
        </section>
      )}

      <section className="conn">
        <h3>Próximo no fluxo</h3>
        {!nextSteps.length && (
          <p className="muted">
            Sem próximo passo — fim do fluxo ou falta `related:` no markdown.
          </p>
        )}
        {nextSteps.map((e) => {
          const isConsume = e.type === 'consumes'
          const target = isConsume ? e.from : e.to
          return (
            <button
              key={e.id}
              type="button"
              className="conn-row"
              onClick={() => onNavigate(target)}
            >
              <span className="rel">{e.type}</span>
              <span className="arrow">{isConsume ? '→ consumido por' : '→'}</span>
              <span>{labelOf(target)}</span>
              <code className="muted">{target}</code>
            </button>
          )
        })}
      </section>

      <section className="conn">
        <h3>Conexões {flowEdgesOnly ? '(fluxo)' : '(todas)'}</h3>
        {!links.out.length && !links.inn.length && (
          <p className="muted">Sem edges neste grafo — enriquecer `related:` no markdown.</p>
        )}
        {links.out.map((e) => (
          <button key={e.id} type="button" className="conn-row" onClick={() => onNavigate(e.to)}>
            <span className="rel">{e.type}</span>
            <span className="arrow">→</span>
            <span>{labelOf(e.to)}</span>
            <code className="muted">{e.to}</code>
          </button>
        ))}
        {links.inn.map((e) => (
          <button key={e.id} type="button" className="conn-row" onClick={() => onNavigate(e.from)}>
            <span className="rel">{e.type}</span>
            <span className="arrow">←</span>
            <span>{labelOf(e.from)}</span>
            <code className="muted">{e.from}</code>
          </button>
        ))}
      </section>

      <dl className="meta">
        <div>
          <dt>Domínio</dt>
          <dd>{node.domain || '—'}</dd>
        </div>
        {Boolean(a.deploy_platform || a.deploy_project) && (
          <div>
            <dt>Deploy (Helm)</dt>
            <dd>
              <div>
                platform: <code>{String(a.deploy_platform || '—')}</code>
              </div>
              {Boolean(a.deploy_product) && (
                <div>
                  product: <code>{String(a.deploy_product)}</code>
                </div>
              )}
              {Boolean(a.deploy_project) && (
                <div>
                  project: <code>{String(a.deploy_project)}</code>
                </div>
              )}
              {Boolean(a.deploy_namespace) && (
                <div>
                  namespace: <code>{String(a.deploy_namespace)}</code>
                </div>
              )}
              {Boolean(a.charts_path) && (
                <div className="muted" style={{ marginTop: 4 }}>
                  <code>{String(a.charts_path)}</code>
                  {a.deploy_env ? ` (${String(a.deploy_env)})` : ''}
                </div>
              )}
            </dd>
          </div>
        )}
        {Array.isArray(a.stack) && a.stack.length > 0 && (
          <div>
            <dt>Stack</dt>
            <dd>
              <div className="stack-list">
                {(a.stack as string[]).map((s) => (
                  <span key={s} className="stack-chip">
                    {s}
                  </span>
                ))}
              </div>
              {(Boolean(a.stack_language) || Boolean(a.stack_runtime_version)) && (
                <div className="muted" style={{ marginTop: 6 }}>
                  {a.stack_language ? String(a.stack_language) : ''}
                  {a.stack_runtime ? ` · ${String(a.stack_runtime)}` : ''}
                  {a.stack_runtime_version ? ` ${String(a.stack_runtime_version)}` : ''}
                </div>
              )}
            </dd>
          </div>
        )}
        {Boolean(a.repo_url) && (
          <div>
            <dt>Git</dt>
            <dd>
              <a href={String(a.repo_url)} target="_blank" rel="noreferrer">
                {String(a.repo || a.repo_url)}
              </a>
            </dd>
          </div>
        )}
        {Boolean(a.infra_path) && (
          <div>
            <dt>Infra (IaC)</dt>
            <dd>
              <code>
                {String(a.infra_repo || 'infrastructure')}/{String(a.infra_path)}
              </code>
              {Boolean(a.infra_git) && (
                <>
                  <br />
                  <a href={String(a.infra_git)} target="_blank" rel="noreferrer">
                    repo infrastructure
                  </a>
                </>
              )}
            </dd>
          </div>
        )}
        {Boolean(a.gcp_project_pattern) && (
          <div>
            <dt>GCP project</dt>
            <dd>
              <code>{String(a.gcp_project_pattern)}</code>
            </dd>
          </div>
        )}
        {Array.isArray(a.publishers) && a.publishers.length > 0 && (
          <div>
            <dt>Publishers (IAM)</dt>
            <dd>
              {(a.publishers as string[]).map((p) => (
                <div key={p}>
                  <code>{p}</code>
                </div>
              ))}
            </dd>
          </div>
        )}
        {Array.isArray(a.subscriptions) && a.subscriptions.length > 0 && (
          <div>
            <dt>Subscriptions</dt>
            <dd>
              {(a.subscriptions as string[]).map((p) => (
                <div key={p}>
                  <code>{p}</code>
                </div>
              ))}
            </dd>
          </div>
        )}
        <div>
          <dt>Fonte doc</dt>
          <dd>
            <code>{node.source}</code>
          </dd>
        </div>
        {Boolean(a.stub) && (
          <div>
            <dt>Stub</dt>
            <dd>nó ainda sem doc própria — criar em services/ libs/ ou topics/</dd>
          </div>
        )}
      </dl>
      <pre className="md-body">{body}</pre>
    </aside>
  )
}
