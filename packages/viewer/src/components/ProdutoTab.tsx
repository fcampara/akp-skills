import { useEffect, useState } from 'react'
import { fetchDocument, splitFrontmatter, type DocLoad } from '../data/docs'
import {
  CONFIANCA_TEXTO,
  parseProduto,
  type ProdutoDoc,
  type ProdutoRegra,
  type ValidacaoRegra,
} from '../data/produto'
import type { ProdutoEstado, ViewProduto } from '../types'
import { MarkdownView } from './MarkdownView'

type OpenDoc = (path: string) => void

/** Selo do estado do arquivo (texto + ícone; cor nunca é o único sinal). */
export const ESTADO_SELO: Record<ProdutoEstado, { cls: string; text: string }> = {
  inferido: { cls: 'seal-revisar', text: '⚠ Inferido' },
  parcial: { cls: 'seal-revisar', text: '⚠ Parcial' },
  validado: { cls: 'seal-ok', text: '✓ Validado' },
}

const VALIDACAO_SELO: Record<ValidacaoRegra, { cls: string; text: string }> = {
  Inferido: { cls: 'seal-revisar', text: '⚠ Inferido' },
  Confirmado: { cls: 'seal-ok', text: '✓ Confirmado' },
  Corrigido: { cls: 'seal-ok', text: '✓ Corrigido' },
  Obsoleta: { cls: 'seal-neutro', text: '⊘ Obsoleta' },
}

const semLink = () => null

/** Markdown curto do arquivo de produto (links relativos abrem a gaveta; `[[id]]` não é resolvido). */
function Md({ text, from, onOpenDoc }: { text: string; from: string; onOpenDoc: OpenDoc }) {
  if (!text.trim()) return null
  return (
    <div className="produto-md">
      <MarkdownView markdown={text} fromDoc={from} resolveNode={semLink} onOpenNode={() => {}} onOpenDoc={onOpenDoc} plain />
    </div>
  )
}

function Faixa({ doc }: { doc: ProdutoDoc }) {
  const ativas = doc.regras.filter((r) => r.validacao !== 'Obsoleta')
  const confirmadas = ativas.filter((r) => r.validacao === 'Confirmado' || r.validacao === 'Corrigido').length
  const quem = doc.validadoPor
    ? ` por ${doc.validadoPor}${doc.validadoEm ? ` em ${doc.validadoEm}` : ''}`
    : ''
  return (
    <div className="produto-faixas">
      {doc.estado === 'validado' ? (
        <p className="produto-faixa seal-ok" role="status">
          ✓ Confirmado{quem}
        </p>
      ) : doc.estado === 'parcial' ? (
        <p className="produto-faixa seal-revisar" role="status">
          ⚠ Parcial: produto confirmou {confirmadas} de {ativas.length} regras{quem ? ` (última rodada${quem})` : ''}
        </p>
      ) : (
        <p className="produto-faixa seal-revisar" role="status">
          ⚠ Inferido do código, produto ainda não confirmou
        </p>
      )}
      {doc.divergenciasPendentes > 0 && (
        <p className="produto-faixa seal-atencao">
          ⚠ Reanálise achou diferença: {doc.divergenciasPendentes}{' '}
          {doc.divergenciasPendentes === 1 ? 'divergência pendente' : 'divergências pendentes'}
        </p>
      )}
    </div>
  )
}

function Regra({ r, from, onOpenDoc }: { r: ProdutoRegra; from: string; onOpenDoc: OpenDoc }) {
  const selo = r.validacao ? VALIDACAO_SELO[r.validacao] : { cls: 'seal-atencao', text: `? ${r.validacaoTexto || 'sem validação'}` }
  const estado = r.validacao ? r.validacao.toLowerCase() : 'invalida'
  const texto = <Md text={r.regra} from={from} onOpenDoc={onOpenDoc} />
  return (
    <li className={`produto-regra regra-${estado}`}>
      <div className="produto-regra-head">
        <code className="produto-id">{r.id}</code>
        <span className={`seal ${selo.cls}`}>{selo.text}</span>
        <span className="produto-confianca">
          {r.confianca ? (
            <>
              <span aria-hidden="true">{r.confianca}</span> {CONFIANCA_TEXTO[r.confianca]}
            </>
          ) : (
            'confiança não informada'
          )}
        </span>
      </div>
      {r.validacao === 'Obsoleta' ? <s>{texto}</s> : texto}
      {r.confiancaNota && <p className="produto-nota">{r.confiancaNota}</p>}
      {r.evidencia && (
        <div className="produto-evidencia">
          <span className="muted">Evidência: </span>
          <Md text={r.evidencia} from={from} onOpenDoc={onOpenDoc} />
        </div>
      )}
    </li>
  )
}

const Cortadas = ({ n }: { n: number }) =>
  n > 0 ? <p className="layer-note">Mais {n} linhas não mostradas aqui: abra o documento inteiro.</p> : null

export type ProdutoContentProps = {
  /** Texto do `.md` de produto. */
  text: string
  source: string
  onOpenDoc: OpenDoc
}

/** Aba Produto já com o markdown em mãos (puro, testável sem DOM). */
export function ProdutoContent({ text, source, onOpenDoc }: ProdutoContentProps) {
  const parsed = parseProduto(text)
  const abrir = (
    <div className="panel-actions">
      <button type="button" className="btn" onClick={() => onOpenDoc(source)}>
        Abrir documento inteiro
      </button>
    </div>
  )
  if (!parsed.ok) {
    return (
      <div className="produto">
        <p className="layer-note" role="note">
          Arquivo fora do formato da aba Produto ({parsed.reason}). Mostrando o documento inteiro.
        </p>
        {abrir}
        <Md text={splitFrontmatter(text).body} from={source} onOpenDoc={onOpenDoc} />
      </div>
    )
  }
  const d = parsed.doc
  const md = (t: string) => <Md text={t} from={source} onOpenDoc={onOpenDoc} />
  return (
    <div className="produto">
      <Faixa doc={d} />
      {abrir}
      <section className="produto-bloco">
        <h3>O que é</h3>
        {md(d.blocos['O que é'])}
      </section>
      <section className="produto-bloco">
        <h3>Quem usa</h3>
        {md(d.blocos['Quem usa'])}
      </section>
      <section className="produto-bloco">
        <h3>O que atende</h3>
        {md(d.blocos['O que atende'])}
      </section>
      <section className="produto-bloco">
        <h3>Regras de negócio ({d.regras.length})</h3>
        {d.regras.length > 0 && (
          <ol className="produto-regras">
            {d.regras.map((r, i) => (
              <Regra key={`${r.id}-${i}`} r={r} from={source} onOpenDoc={onOpenDoc} />
            ))}
          </ol>
        )}
        <Cortadas n={d.cortadas.regras} />
        {md(d.regrasResto)}
      </section>
      <section className="produto-bloco">
        <h3>O que não faz</h3>
        {md(d.blocos['O que não faz'])}
      </section>
      <section className="produto-bloco">
        <h3>Dúvidas para produto ({d.duvidas.length})</h3>
        {d.duvidas.length > 0 && (
          <ol className="produto-duvidas">
            {d.duvidas.map((q, i) => (
              <li key={`${q.id}-${i}`}>
                <code className="produto-id">{q.id}</code> {md(q.pergunta)}
                {q.porQue && (
                  <p className="produto-nota">
                    <span className="muted">Por que importa: </span>
                    {q.porQue}
                  </p>
                )}
                {q.origem && (
                  <p className="produto-nota">
                    <span className="muted">Origem: </span>
                    {q.origem}
                  </p>
                )}
              </li>
            ))}
          </ol>
        )}
        <Cortadas n={d.cortadas.duvidas} />
        {md(d.duvidasResto)}
      </section>
      {d.divergencias !== null && (
        <section className="produto-bloco">
          <h3>Divergências da reanálise</h3>
          {md(d.divergencias)}
        </section>
      )}
      <section className="produto-bloco">
        <h3>Validação</h3>
        <dl className="meta">
          <div>
            <dt>Estado</dt>
            <dd>
              <span className={`seal ${ESTADO_SELO[d.estado].cls}`}>{ESTADO_SELO[d.estado].text}</span>
            </dd>
          </div>
          <div>
            <dt>Última rodada</dt>
            <dd>
              {d.validadoPor ? `${d.validadoPor}${d.validadoEm ? ` em ${d.validadoEm}` : ''}` : 'ainda não validado'}
            </dd>
          </div>
          {d.validacao.comentarios && (
            <div>
              <dt>Comentários</dt>
              <dd>{d.validacao.comentarios}</dd>
            </div>
          )}
        </dl>
        {md(d.validacao.resto)}
      </section>
      {d.extras.map((x, i) => (
        <section key={`${x.titulo}-${i}`} className="produto-bloco">
          <h3>{x.titulo}</h3>
          {md(x.md)}
        </section>
      ))}
    </div>
  )
}

/** Aba Produto: busca `/doc?source=docs/produto/<slug>.md` e mostra os blocos. Use `key={source}`. */
export function ProdutoTab({ produto, onOpenDoc }: { produto: ViewProduto; onOpenDoc: OpenDoc }) {
  const [load, setLoad] = useState<DocLoad | null>(null)
  useEffect(() => {
    let vivo = true
    fetchDocument(produto.source).then((r) => vivo && setLoad(r))
    return () => {
      vivo = false
    }
  }, [produto.source])

  if (!load)
    return (
      <p className="muted" role="status" aria-live="polite">
        Carregando aba Produto…
      </p>
    )
  if ('error' in load)
    return (
      <p className="layer-note" role="alert">
        {load.error === 'not_found' ? (
          <>
            Arquivo de produto não encontrado: <code>{produto.source}</code>. Gere o <code>view.json</code> de novo.
          </>
        ) : (
          'Falha ao carregar a aba Produto. Recarregue a página.'
        )}
      </p>
    )
  return <ProdutoContent text={load.text} source={produto.source} onOpenDoc={onOpenDoc} />
}
