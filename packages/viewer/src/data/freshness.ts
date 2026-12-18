// Selos de frescor e a lista da Saúde, a partir de graph/lint.json (gerado pelo lint do AKP).
import { normalizePath } from './search'

export const LINT_URL = '/knowledge/graph/lint.json'
export const LINT_COMMAND = 'python skills/akp-knowledge/scripts/lint_knowledge.py --context <raiz>'

export type LintMetrics = {
  commit?: string | null
  ref?: string | null
  behind?: number | null
  changed?: number | null
  commit_date?: string | null
  estimated?: boolean
  repo?: string | null
}

export type LintEntry = {
  kind?: string
  codes?: string[]
  warns?: string[]
  info?: string[]
  metrics?: LintMetrics | null
}

export type LintReport = {
  generated_at?: string
  docs: Record<string, LintEntry>
}

export type Severity = 'atencao' | 'revisar' | 'ok' | 'neutro'

export type Seal = { code: string; label: string; severity: Severity }

export const SEVERITY_LABEL: Record<Severity, string> = {
  atencao: 'Atenção',
  revisar: 'Revisar',
  ok: 'Em dia',
  neutro: 'Sem checagem',
}

const SEVERITY_ORDER: Severity[] = ['atencao', 'revisar', 'neutro', 'ok']

const CODE_SEALS: Record<string, { label: (m?: LintMetrics | null) => string; severity: Severity }> = {
  stale: {
    label: (m) => (typeof m?.behind === 'number' ? `Velha: ${m.behind} commits` : 'Velha'),
    severity: 'atencao',
  },
  vanished: { label: () => 'Caminhos citados sumiram', severity: 'atencao' },
  unknown_commit: { label: () => 'Commit analisado não existe', severity: 'atencao' },
  pending: { label: () => 'Divergências pendentes', severity: 'revisar' },
  inferred: { label: () => 'Muito inferido', severity: 'revisar' },
  no_stamp: { label: () => 'Sem carimbo', severity: 'revisar' },
  broken_links: { label: () => 'Links quebrados', severity: 'revisar' },
  invalid_frontmatter: { label: () => 'Frontmatter inválido', severity: 'revisar' },
}

/**
 * Selos de um documento. Sem entrada no lint: nenhum selo (nunca "em dia" por falta de dado).
 * Códigos desconhecidos viram um selo "revisar" com o próprio código.
 */
export function sealsFor(entry: LintEntry | undefined | null): Seal[] {
  if (!entry) return []
  const codes = entry.codes ?? []
  if (codes.length) {
    const seals = codes.map((code) => {
      const known = CODE_SEALS[code]
      return known
        ? { code, label: known.label(entry.metrics), severity: known.severity }
        : { code, label: code, severity: 'revisar' as Severity }
    })
    return seals.sort((a, b) => SEVERITY_ORDER.indexOf(a.severity) - SEVERITY_ORDER.indexOf(b.severity))
  }
  if (entry.kind === 'analysis') {
    if (!entry.metrics) return [{ code: 'unchecked', label: 'Sem checagem', severity: 'neutro' }]
    if (entry.metrics.behind === 0) return [{ code: 'fresh', label: 'Em dia', severity: 'ok' }]
    // Há métricas mas `behind` não é 0 e não há código: não afirmamos nada.
    return [{ code: 'unchecked', label: 'Sem checagem', severity: 'neutro' }]
  }
  return []
}

/** A entrada do lint para um caminho de documento (`docs/...md`). */
export function lintEntryFor(report: LintReport | null, docPath: string | null | undefined): LintEntry | undefined {
  if (!report || !docPath) return undefined
  const key = normalizePath(docPath)
  return report.docs[key] ?? report.docs[key.replace(/\//g, '\\')]
}

export type HealthRow = { doc: string; seal: Seal; detail: string }

const WARN_HINT: Record<string, RegExp> = {
  stale: /velha/i,
  vanished: /sumiram/i,
  inferred: /inferido/i,
  no_stamp: /carimbo|analyzed_commit/i,
  unknown_commit: /commit/i,
  pending: /diverg/i,
  broken_links: /link/i,
  invalid_frontmatter: /frontmatter|yaml/i,
}

function detailFor(code: string, entry: LintEntry): string {
  const m = entry.metrics as (LintMetrics & { vanished?: string[]; broken_links?: string[] }) | null | undefined
  if (code === 'stale' && m && typeof m.behind === 'number') {
    const parts = [`${m.behind} commits`]
    if (typeof m.changed === 'number') parts.push(`${m.changed} arquivos mudaram`)
    if (m.commit) parts.push(`desde ${m.commit.slice(0, 8)}${m.ref ? ` em ${m.ref}` : ''}`)
    if (m.estimated) parts.push('commit estimado pela data')
    return parts.join(' · ')
  }
  if (code === 'vanished' && m?.vanished?.length) return m.vanished.join(', ')
  if (code === 'broken_links' && m?.broken_links?.length) return m.broken_links.join(', ')
  const hint = WARN_HINT[code]
  const warn = hint && (entry.warns ?? []).find((w) => hint.test(w))
  return warn ?? ''
}

/** Linhas da Saúde: só documentos com problema, por gravidade e depois por caminho. */
export function healthRows(report: LintReport | null): HealthRow[] {
  if (!report) return []
  const rows: HealthRow[] = []
  for (const [doc, entry] of Object.entries(report.docs)) {
    for (const seal of sealsFor(entry)) {
      if (seal.severity === 'ok') continue
      rows.push({ doc: normalizePath(doc), seal, detail: seal.code === 'unchecked' ? 'Análise sem métricas no lint' : detailFor(seal.code, entry) })
    }
  }
  return rows.sort(
    (a, b) =>
      SEVERITY_ORDER.indexOf(a.seal.severity) - SEVERITY_ORDER.indexOf(b.seal.severity) || a.doc.localeCompare(b.doc),
  )
}

/** Contagem de documentos por pior gravidade (cada documento conta uma vez). */
export function severityCounts(report: LintReport | null): Record<Severity, number> {
  const counts: Record<Severity, number> = { atencao: 0, revisar: 0, ok: 0, neutro: 0 }
  if (!report) return counts
  for (const entry of Object.values(report.docs)) {
    const worst = sealsFor(entry)[0]
    if (worst) counts[worst.severity] += 1
  }
  return counts
}

let cached: Promise<LintReport | null> | null = null

/** Carrega o lint.json; `null` quando o arquivo não existe. */
export function loadLint(fetcher: typeof fetch = fetch): Promise<LintReport | null> {
  if (!cached) {
    cached = (async () => {
      const res = await fetcher(LINT_URL)
      if (!res.ok) return null
      const raw = (await res.json()) as Partial<LintReport>
      return raw && typeof raw.docs === 'object' && raw.docs ? { generated_at: raw.generated_at, docs: raw.docs } : null
    })().catch(() => {
      cached = null
      return null
    })
  }
  return cached
}
