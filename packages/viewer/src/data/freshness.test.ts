import { describe, expect, it } from 'vitest'
import { healthRows, lintEntryFor, sealsFor, severityCounts, type LintReport } from './freshness'

const report: LintReport = {
  docs: {
    'docs/a/velha.md': {
      kind: 'analysis',
      codes: ['inferred', 'stale'],
      warns: ['6 Inferido x 5 Confirmado', 'análise velha: 31 commit(s)'],
      metrics: { behind: 31, changed: 88, commit: '651af72a22b4', ref: 'origin/HEAD' },
    },
    'docs/a/ok.md': { kind: 'analysis', codes: [], metrics: { behind: 0 } },
    'docs/a/sem.md': { kind: 'analysis', codes: [] },
    'docs/a/doc.md': { kind: 'doc', codes: [] },
    'docs/a/links.md': { kind: 'doc', codes: ['broken_links'], metrics: { broken_links: ['../x.md'] } as never },
  },
}

describe('sealsFor', () => {
  it('traduz os códigos e põe atenção antes de revisar', () => {
    const seals = sealsFor(report.docs['docs/a/velha.md'])
    expect(seals.map((s) => [s.label, s.severity])).toEqual([
      ['Velha: 31 commits', 'atencao'],
      ['Muito inferido', 'revisar'],
    ])
  })

  it('só diz "em dia" com behind == 0', () => {
    expect(sealsFor(report.docs['docs/a/ok.md'])).toEqual([{ code: 'fresh', label: 'Em dia', severity: 'ok' }])
    expect(sealsFor(report.docs['docs/a/sem.md'])[0].label).toBe('Sem checagem')
  })

  it('sem entrada ou documento comum sem código: nenhum selo', () => {
    expect(sealsFor(undefined)).toEqual([])
    expect(sealsFor(report.docs['docs/a/doc.md'])).toEqual([])
  })
})

describe('um caso de cada código', () => {
  const cases: [string, string, string][] = [
    ['stale', 'Velha: 4 commits', 'atencao'],
    ['vanished', 'Caminhos citados sumiram', 'atencao'],
    ['unknown_commit', 'Commit analisado não existe', 'atencao'],
    ['pending', 'Divergências pendentes', 'revisar'],
    ['inferred', 'Muito inferido', 'revisar'],
    ['no_stamp', 'Sem carimbo', 'revisar'],
    ['broken_links', 'Links quebrados', 'revisar'],
  ]
  it.each(cases)('%s → %s (%s)', (code, label, severity) => {
    const seals = sealsFor({ kind: 'analysis', codes: [code], metrics: { behind: 4 } })
    expect(seals[0]).toMatchObject({ code, label, severity })
  })
})

describe('lintEntryFor', () => {
  it('aceita barra invertida', () => {
    expect(lintEntryFor(report, 'docs\\a\\ok.md')).toBe(report.docs['docs/a/ok.md'])
    expect(lintEntryFor(null, 'docs/a/ok.md')).toBeUndefined()
  })
})

describe('healthRows', () => {
  it('lista só problemas, por gravidade, com detalhe', () => {
    const rows = healthRows(report)
    expect(rows.map((r) => [r.doc, r.seal.code])).toEqual([
      ['docs/a/velha.md', 'stale'],
      ['docs/a/links.md', 'broken_links'],
      ['docs/a/velha.md', 'inferred'],
      ['docs/a/sem.md', 'unchecked'],
    ])
    expect(rows[0].detail).toContain('88 arquivos mudaram')
    expect(rows[1].detail).toBe('../x.md')
    expect(rows[2].detail).toContain('Inferido')
  })

  it('conta cada documento pela pior gravidade', () => {
    expect(severityCounts(report)).toEqual({ atencao: 1, revisar: 1, ok: 1, neutro: 1 })
    expect(healthRows(null)).toEqual([])
  })
})
