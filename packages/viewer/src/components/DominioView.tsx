import { useEffect, useMemo, useState } from 'react'
import { fetchDocument, splitFrontmatter, type DocLoad } from '../data/docs'
import {
  MAX_CONCEITOS_POR_DOMINIO,
  MAX_DOMINIOS,
  MAX_SERVICOS_POR_DOMINIO,
  VIEW_BUILD_COMMAND,
  type ViewLoad,
} from '../data/view'
import type { ViewDominio, ViewDominioServico, ViewNode } from '../types'
import { MarkdownView, type NodeTarget } from './MarkdownView'
import { ESTADO_SELO } from './ProdutoTab'

type Props = {
  view: ViewLoad | null
  /** Domínio aberto (`?view=produto&dominio=<id>`); null = lista de domínios. */
  dominio: string | null
  /** Rótulo de um id do grafo (conceitos); o próprio id quando não há nó. */
  labelOf: (id: string) => string
  resolveNode: (target: string) => NodeTarget
  onOpenNode: (id: string) => void
  onOpenDoc: (path: string) => void
  onDominio: (id: string | null) => void
  /** Abre a ficha do serviço (`svc:<slug>`) no grafo, na aba Produto quando houver. */
  onServico: (slug: string) => void
}

/** Teto do leitor (o parser já corta; aqui vale para qualquer `ViewData` que chegue). */
export function capDominios(dominios: readonly ViewDominio[] | undefined): ViewDominio[] {
  return (dominios ?? []).slice(0, MAX_DOMINIOS).map((d) => ({
    ...d,
    conceitos: d.conceitos.slice(0, MAX_CONCEITOS_POR_DOMINIO),
    servicos: d.servicos.slice(0, MAX_SERVICOS_POR_DOMINIO),
  }))
}

const plural = (n: number, um: string, varios: string) => `${n} ${n === 1 ? um : varios}`

function Selo({ s }: { s: ViewDominioServico }) {
  if (!s.produto || !s.validacao) return <span className="seal seal-neutro">Sem aba Produto</span>
  const selo = ESTADO_SELO[s.validacao]
  return <span className={`seal ${selo.cls}`}>{selo.text}</span>
}

/** README do domínio (regras que valem para vários serviços), buscado por `/doc?source=`. */
function DominioReadme({ source, resolveNode, onOpenNode, onOpenDoc }: { source: string } & Pick<
  Props,
  'resolveNode' | 'onOpenNode' | 'onOpenDoc'
>) {
  const [load, setLoad] = useState<DocLoad | null>(null)
  useEffect(() => {
    let vivo = true
    setLoad(null)
    fetchDocument(source).then((r) => vivo && setLoad(r))
    return () => {
      vivo = false
    }
  }, [source])
  if (!load)
    return (
      <p className="muted" role="status" aria-live="polite">
        Carregando regras do domínio…
      </p>
    )
  if ('error' in load)
    return (
      <p className="layer-note" role="alert">
        {load.error === 'not_found' ? (
          <>
            README do domínio não encontrado: <code>{source}</code>. Gere o <code>view.json</code> de novo.
          </>
        ) : (
          'Falha ao carregar o README do domínio. Recarregue a página.'
        )}
      </p>
    )
  return (
    <div className="dominio-readme">
      <MarkdownView
        markdown={splitFrontmatter(load.text).body}
        fromDoc={source}
        resolveNode={resolveNode}
        onOpenNode={onOpenNode}
        onOpenDoc={(p) => onOpenDoc(p)}
        plain
      />
      <button type="button" className="btn small" onClick={() => onOpenDoc(source)}>
        Abrir documento inteiro
      </button>
    </div>
  )
}

function Lista({ dominios, onDominio }: { dominios: ViewDominio[]; onDominio: Props['onDominio'] }) {
  if (dominios.length === 0)
    return (
      <div className="health-empty" role="status">
        <p>
          O <code>graph/view.json</code> não tem domínios. Rode <code>{VIEW_BUILD_COMMAND}</code> com os arquivos de
          produto e recarregue.
        </p>
      </div>
    )
  return (
    <ul className="dominio-lista" aria-label="Domínios">
      {dominios.map((d) => {
        const comProduto = d.servicos.filter((s) => s.produto).length
        return (
          <li key={d.id}>
            <button type="button" className="dominio-item" onClick={() => onDominio(d.id)}>
              <strong>{d.id}</strong>
              <span className="muted">
                {plural(d.servicos.length, 'serviço', 'serviços')} · {comProduto} com aba Produto ·{' '}
                {d.readme ? 'com regras do domínio' : 'sem regras do domínio'}
              </span>
            </button>
          </li>
        )
      })}
    </ul>
  )
}

function Detalhe({
  d,
  nodes,
  ...p
}: { d: ViewDominio; nodes: ReadonlyMap<string, ViewNode> } & Omit<Props, 'view' | 'dominio'>) {
  return (
    <>
      <p>
        <button type="button" className="btn small" onClick={() => p.onDominio(null)}>
          ← Todos os domínios
        </button>
      </p>
      <h2 id="dominio-title">Domínio {d.id}</h2>

      <section className="dominio-bloco" aria-labelledby="dominio-regras">
        <h3 id="dominio-regras">Regras do domínio</h3>
        {d.readme ? (
          <DominioReadme
            key={d.readme}
            source={d.readme}
            resolveNode={p.resolveNode}
            onOpenNode={p.onOpenNode}
            onOpenDoc={p.onOpenDoc}
          />
        ) : (
          <p className="layer-note" role="note">
            Sem regras de domínio escritas. Regra que vale para vários serviços vai no{' '}
            <code>docs/domains/{d.id}/README.md</code>.
          </p>
        )}
      </section>

      <section className="dominio-bloco" aria-labelledby="dominio-conceitos">
        <h3 id="dominio-conceitos">Conceitos ({d.conceitos.length})</h3>
        {d.conceitos.length === 0 ? (
          <p className="muted">Nenhum conceito neste domínio.</p>
        ) : (
          <ul className="dominio-conceitos">
            {d.conceitos.map((c) => (
              <li key={c}>
                <button type="button" className="btn link-inline" onClick={() => p.onOpenNode(c)}>
                  {p.labelOf(c)}
                </button>
              </li>
            ))}
          </ul>
        )}
      </section>

      <section className="dominio-bloco" aria-labelledby="dominio-servicos">
        <h3 id="dominio-servicos">Serviços ({d.servicos.length})</h3>
        {d.servicos.length === 0 ? (
          <p className="muted">Nenhum serviço neste domínio.</p>
        ) : (
          <div className="md-scroll" tabIndex={0} role="region" aria-label={`Serviços do domínio ${d.id}`}>
            <table className="health-table dominio-servicos">
              <thead>
                <tr>
                  <th scope="col">Serviço</th>
                  <th scope="col">Aba Produto</th>
                  <th scope="col">Regras</th>
                  <th scope="col">Confirmadas</th>
                  <th scope="col">Dúvidas</th>
                </tr>
              </thead>
              <tbody>
                {d.servicos.map((s) => (
                  <tr key={s.slug}>
                    <td>
                      <button type="button" className="btn link-inline" onClick={() => p.onServico(s.slug)}>
                        {nodes.get(`svc:${s.slug}`)?.label ?? s.slug}
                      </button>
                    </td>
                    <td>
                      <Selo s={s} />
                    </td>
                    <td>{s.produto ? s.regras : '—'}</td>
                    <td>{s.produto ? s.confirmadas : '—'}</td>
                    <td>{s.produto ? s.duvidas : '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </>
  )
}

/** Visão Produto: domínios como porta de entrada (bloco `dominios` do view.json). */
export function DominioView(p: Props) {
  const data = p.view?.status === 'ok' ? p.view.data : null
  const dominios = useMemo(() => capDominios(data?.dominios), [data])
  const nodes = useMemo(() => new Map((data?.nodes ?? []).map((n) => [n.id, n])), [data])
  const atual = p.dominio ? dominios.find((d) => d.id === p.dominio) ?? null : null

  return (
    <section className="health dominio-view" aria-labelledby={atual ? 'dominio-title' : 'dominios-title'}>
      {!p.view && (
        <p className="muted" role="status" aria-live="polite">
          Carregando domínios…
        </p>
      )}
      {p.view && p.view.status !== 'ok' && (
        <>
          <h2 id="dominios-title">Domínios</h2>
          <div className="health-empty" role="alert">
            <p>
              {p.view.status === 'missing' ? (
                <>
                  Sem <code>graph/view.json</code> no contexto.
                </>
              ) : (
                <>
                  <code>graph/view.json</code> inválido ({p.view.reason}).
                </>
              )}{' '}
              Rode <code>{VIEW_BUILD_COMMAND}</code> e recarregue.
            </p>
          </div>
        </>
      )}
      {data && atual && <Detalhe d={atual} nodes={nodes} {...p} />}
      {data && !atual && (
        <>
          <h2 id="dominios-title">Domínios</h2>
          {p.dominio && (
            <p className="layer-note" role="alert">
              O domínio <code>{p.dominio}</code> não está no <code>view.json</code>. Escolha um da lista.
            </p>
          )}
          <p className="muted">
            Cada domínio reúne as regras que valem para vários serviços, os conceitos e os serviços com a aba Produto.
          </p>
          <Lista dominios={dominios} onDominio={p.onDominio} />
        </>
      )}
    </section>
  )
}
