import { useEffect, useMemo, useRef, useState, type KeyboardEvent as ReactKeyboardEvent } from 'react'
import {
  loadCorpusSearch,
  SEARCH_INDEX_COMMAND,
  snippet,
  type CorpusSearch,
  type SearchHit,
  type SearchLoad,
} from '../data/search'
import { typeLabel } from '../graph/cyElements'

type Props = {
  query: string
  tipo: string | null
  dominio: string | null
  onChange: (next: { q?: string; tipo?: string | null; dominio?: string | null }) => void
  onPick: (hit: SearchHit) => void
  /** Avisa quando o índice ficou pronto (o resto do app reaproveita o mapa id → caminho). */
  onIndex?: (search: CorpusSearch) => void
}

type IndexState =
  | { status: 'idle' }
  | { status: 'loading' }
  | { status: 'missing' }
  | { status: 'error' }
  | { status: 'ready'; load: SearchLoad }

function isTypingTarget(el: EventTarget | null): boolean {
  if (!(el instanceof HTMLElement)) return false
  return el.isContentEditable || ['INPUT', 'TEXTAREA', 'SELECT'].includes(el.tagName)
}

export function SearchBox({ query, tipo, dominio, onChange, onPick, onIndex }: Props) {
  const inputRef = useRef<HTMLInputElement>(null)
  const boxRef = useRef<HTMLDivElement>(null)
  const [open, setOpen] = useState(() => !!query)
  const [active, setActive] = useState(0)
  const [index, setIndex] = useState<IndexState>({ status: 'idle' })
  const onIndexRef = useRef(onIndex)
  onIndexRef.current = onIndex

  const ensureIndex = () => {
    if (index.status !== 'idle' && index.status !== 'error') return
    setIndex({ status: 'loading' })
    loadCorpusSearch()
      .then((load) => {
        if (!load) return setIndex({ status: 'missing' })
        setIndex({ status: 'ready', load })
        onIndexRef.current?.(load.search)
      })
      .catch(() => setIndex({ status: 'error' }))
  }

  // Estado vindo da URL com ?q=: carrega e mostra os resultados.
  useEffect(() => {
    if (query) ensureIndex()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  // Ctrl+K / ⌘K e "/" abrem a pesquisa.
  useEffect(() => {
    const onKey = (e: globalThis.KeyboardEvent) => {
      const combo = (e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k'
      const slash = e.key === '/' && !e.ctrlKey && !e.metaKey && !e.altKey && !isTypingTarget(e.target)
      if (!combo && !slash) return
      e.preventDefault()
      inputRef.current?.focus()
      inputRef.current?.select()
      setOpen(true)
      ensureIndex()
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  })

  const search = index.status === 'ready' ? index.load.search : null
  const { hits, ms } = useMemo(() => {
    if (!search || !query.trim()) return { hits: [] as SearchHit[], ms: 0 }
    const t0 = performance.now()
    const hits = search.search(query, { tipo: tipo ?? undefined, dominio: dominio ?? undefined }, 20)
    return { hits, ms: performance.now() - t0 }
  }, [search, query, tipo, dominio])

  useEffect(() => setActive(0), [query, tipo, dominio])

  const listId = 'search-results'
  const optionId = (i: number) => `search-opt-${i}`
  const expanded = open && !!query.trim()

  const pick = (hit: SearchHit) => {
    setOpen(false)
    onPick(hit)
  }

  const onKeyDown = (e: ReactKeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'ArrowDown') {
      e.preventDefault()
      setOpen(true)
      setActive((i) => (hits.length ? (i + 1) % hits.length : 0))
    } else if (e.key === 'ArrowUp') {
      e.preventDefault()
      setActive((i) => (hits.length ? (i - 1 + hits.length) % hits.length : 0))
    } else if (e.key === 'Enter') {
      const hit = hits[active]
      if (expanded && hit) {
        e.preventDefault()
        pick(hit)
      }
    } else if (e.key === 'Escape') {
      if (open) {
        e.preventDefault()
        e.stopPropagation()
        setOpen(false)
      } else if (query) {
        onChange({ q: '' })
      }
    }
  }

  return (
    <div
      className="search"
      ref={boxRef}
      onBlur={(e) => {
        if (!boxRef.current?.contains(e.relatedTarget as Node | null)) setOpen(false)
      }}
    >
      <label className="sr-only" htmlFor="search-input">
        Pesquisar em todo o corpus
      </label>
      <input
        id="search-input"
        ref={inputRef}
        type="search"
        className="search-input"
        placeholder="Pesquisar em todo o corpus…  (Ctrl+K)"
        autoComplete="off"
        spellCheck={false}
        role="combobox"
        aria-expanded={expanded}
        aria-controls={listId}
        aria-autocomplete="list"
        aria-activedescendant={expanded && hits[active] ? optionId(active) : undefined}
        value={query}
        onFocus={() => {
          setOpen(true)
          ensureIndex()
        }}
        onChange={(e) => {
          setOpen(true)
          ensureIndex()
          onChange({ q: e.target.value })
        }}
        onKeyDown={onKeyDown}
      />
      {expanded && (
        <div className="search-pop">
          <div className="search-filters">
            <label>
              <span>Tipo</span>
              <select value={tipo ?? ''} onChange={(e) => onChange({ tipo: e.target.value || null })}>
                <option value="">Todos</option>
                {(search?.types ?? (tipo ? [tipo] : [])).map((t) => (
                  <option key={t} value={t}>
                    {typeLabel(t)}
                  </option>
                ))}
              </select>
            </label>
            <label>
              <span>Domínio</span>
              <select value={dominio ?? ''} onChange={(e) => onChange({ dominio: e.target.value || null })}>
                <option value="">Todos</option>
                {(search?.domains ?? (dominio ? [dominio] : [])).map((d) => (
                  <option key={d} value={d}>
                    {d}
                  </option>
                ))}
              </select>
            </label>
          </div>
          {index.status === 'loading' && (
            <p className="search-note" role="status" aria-live="polite">
              Carregando o índice de pesquisa…
            </p>
          )}
          {index.status === 'missing' && (
            <p className="search-note" role="alert">
              Índice de pesquisa não encontrado. Gere com <code>{SEARCH_INDEX_COMMAND}</code>.
            </p>
          )}
          {index.status === 'error' && (
            <p className="search-note" role="alert">
              Não foi possível carregar o índice.{' '}
              <button type="button" className="btn small" onClick={ensureIndex}>
                Tentar de novo
              </button>
            </p>
          )}
          {search && !hits.length && (
            <p className="search-note" role="status">
              Nada encontrado para “{query.trim()}”. Tente outra palavra, menos termos
              {tipo || dominio ? ' ou tire os filtros de Tipo e Domínio' : ''}. A pesquisa ignora acentos e aceita o
              começo da palavra.
            </p>
          )}
          <ul className="search-list" role="listbox" id={listId} aria-label="Resultados da pesquisa">
            {hits.map((hit, i) => (
              <li
                key={hit.chunkId}
                id={optionId(i)}
                role="option"
                aria-selected={i === active}
                className={`search-opt${i === active ? ' active' : ''}`}
                onMouseDown={(e) => e.preventDefault()}
                onMouseEnter={() => setActive(i)}
                onClick={() => pick(hit)}
              >
                <span className="search-opt-head">
                  <span className={`type-dot t-${hit.type}`} aria-hidden="true" />
                  <strong>{hit.label}</strong>
                  <span className="muted">
                    {typeLabel(hit.type)}
                    {hit.domain ? ` · ${hit.domain}` : ''}
                    {hit.section ? ` · ${hit.section}` : ''}
                  </span>
                </span>
                <span className="search-snippet">
                  {snippet(hit.text, hit.terms).map((p, j) => (p.hit ? <mark key={j}>{p.text}</mark> : <span key={j}>{p.text}</span>))}
                </span>
              </li>
            ))}
          </ul>
          {search && (
            <p className="search-foot muted" aria-live="polite">
              {hits.length} resultado{hits.length === 1 ? '' : 's'} · busca em {ms.toFixed(1)} ms · índice:{' '}
              {search.docs} documentos, carregado em {Math.round(index.status === 'ready' ? index.load.totalMs : 0)} ms
            </p>
          )}
        </div>
      )}
    </div>
  )
}
