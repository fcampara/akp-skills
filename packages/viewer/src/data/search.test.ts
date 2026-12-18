import { describe, expect, it } from 'vitest'
import { buildCorpusSearch, normalizeText, snippet, type SearchChunk } from './search'

function chunk(over: Partial<SearchChunk> & { id: string; chunk_id: string }): SearchChunk {
  const text = over.text ?? ''
  return {
    type: 'service',
    domain: null,
    label: over.id,
    path: `docs\\x\\${over.id.split(':')[1]}.md`,
    section: null,
    search_text: normalizeText(`${over.label ?? over.id} ${text}`),
    text,
    ...over,
  }
}

const chunks: SearchChunk[] = [
  chunk({ id: 'external_system:consul-kv', chunk_id: 'external_system:consul-kv#preamble', type: 'external_system', label: 'Consul KV', text: 'Configuração distribuída.' }),
  chunk({ id: 'svc:pagamentos', chunk_id: 'svc:pagamentos#a', domain: 'payments', label: 'Pagamentos', text: 'Lê a configuração do consul na inicialização.' }),
  chunk({ id: 'svc:pagamentos', chunk_id: 'svc:pagamentos#b', domain: 'payments', label: 'Pagamentos', section: 'Deploy', text: 'Consul de novo.' }),
  chunk({ id: 'concept:sessao', chunk_id: 'concept:sessao#a', type: 'concept', domain: 'auth', label: 'Sessão', text: 'Expiração de sessão.' }),
]

describe('normalizeText', () => {
  it('remove acentos e baixa a caixa', () => {
    expect(normalizeText('Sessão Configuração')).toBe('sessao configuracao')
  })
})

describe('buildCorpusSearch', () => {
  const s = buildCorpusSearch({ chunks })

  it('põe o nó com o termo no rótulo em primeiro', () => {
    const hits = s.search('consul')
    expect(hits[0].nodeId).toBe('external_system:consul-kv')
    expect(hits.map((h) => h.nodeId)).toContain('svc:pagamentos')
  })

  it('devolve um resultado por documento', () => {
    const hits = s.search('consul')
    expect(hits.filter((h) => h.nodeId === 'svc:pagamentos')).toHaveLength(1)
  })

  it('filtra por tipo e domínio', () => {
    expect(s.search('consul', { tipo: 'service' }).map((h) => h.nodeId)).toEqual(['svc:pagamentos'])
    expect(s.search('consul', { dominio: 'auth' })).toEqual([])
  })

  it('acha sem acento e por prefixo', () => {
    expect(s.search('sessao')[0].nodeId).toBe('concept:sessao')
    expect(s.search('Sessão')[0].nodeId).toBe('concept:sessao')
    expect(s.search('expira')[0].nodeId).toBe('concept:sessao')
  })

  it('consulta vazia não traz nada', () => {
    expect(s.search('   ')).toEqual([])
  })

  it('lista tipos, domínios e caminho por id', () => {
    expect(s.types).toEqual(['concept', 'external_system', 'service'])
    expect(s.domains).toEqual(['auth', 'payments'])
    expect(s.pathById.get('svc:pagamentos')).toBe('docs/x/pagamentos.md')
  })
})

describe('snippet', () => {
  it('marca o termo mantendo a grafia original', () => {
    const parts = snippet('Antes. A Configuração fica aqui.', ['configuracao'])
    expect(parts.find((p) => p.hit)?.text).toBe('Configuração')
  })

  it('corta em volta do termo', () => {
    const long = `${'a '.repeat(200)}alvo ${'b '.repeat(200)}`
    const parts = snippet(long, ['alvo'], 20)
    expect(parts[0].text).toBe('…')
    expect(parts.at(-1)?.text).toBe('…')
    expect(parts.some((p) => p.hit && p.text === 'alvo')).toBe(true)
  })
})
