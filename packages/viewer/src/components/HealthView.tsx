import { useMemo } from 'react'
import {
  healthRows,
  LINT_COMMAND,
  SEVERITY_LABEL,
  severityCounts,
  type LintReport,
  type Severity,
} from '../data/freshness'
import { FreshnessSeal } from './FreshnessSeal'

type Props = {
  lint: LintReport | null
  loading: boolean
  onOpen: (path: string) => void
}

const ORDER: Severity[] = ['atencao', 'revisar', 'neutro', 'ok']

export function HealthView({ lint, loading, onOpen }: Props) {
  const rows = useMemo(() => healthRows(lint), [lint])
  const counts = useMemo(() => severityCounts(lint), [lint])

  return (
    <section className="health" aria-labelledby="health-title">
      <h2 id="health-title">Saúde do corpus</h2>
      {loading && (
        <p role="status" aria-live="polite" className="muted">
          Carregando lint…
        </p>
      )}
      {!loading && !lint && (
        <div className="health-empty" role="status">
          <p>
            Sem <code>graph/lint.json</code>: nenhum documento recebe selo de frescor.
          </p>
          <p>
            Gere com <code>{LINT_COMMAND}</code> e recarregue.
          </p>
        </div>
      )}
      {lint && (
        <>
          <p className="muted">
            {Object.keys(lint.docs).length} documentos checados pelo lint
            {lint.generated_at ? ` em ${lint.generated_at}` : ''}. Documentos fora do lint ficam sem selo.
          </p>
          <ul className="health-counts" aria-label="Documentos por gravidade">
            {ORDER.map((s) => (
              <li key={s} className={`health-count seal-${s}`}>
                <strong>{counts[s]}</strong> <span>{SEVERITY_LABEL[s]}</span>
              </li>
            ))}
          </ul>
          {rows.length === 0 ? (
            <p>Nenhum problema apontado pelo lint.</p>
          ) : (
            <div className="md-scroll" tabIndex={0} role="region" aria-label="Problemas por documento">
              <table className="health-table">
                <thead>
                  <tr>
                    <th scope="col">Documento</th>
                    <th scope="col">Problema</th>
                    <th scope="col">Detalhe</th>
                    <th scope="col">
                      <span className="sr-only">Ação</span>
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((r) => (
                    <tr key={`${r.doc}-${r.seal.code}`}>
                      <td>
                        <code>{r.doc}</code>
                      </td>
                      <td>
                        <FreshnessSeal seal={r.seal} />
                      </td>
                      <td className="health-detail">{r.detail || '—'}</td>
                      <td>
                        <button type="button" className="btn" onClick={() => onOpen(r.doc)}>
                          Abrir
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}
    </section>
  )
}
