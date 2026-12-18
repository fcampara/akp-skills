// Estado do viewer na query string:
//   grafo    ?focus=&sel=&types=&gcp=&flow=&runtime=&hl=
//   leitura  ?doc=<caminho>&sec=<slug>
//   pesquisa ?q=&tipo=&dominio=
//   telas    ?view=saude | ?view=produto (lista de domínios) &dominio=<id> (um domínio)
//            `dominio` é a mesma chave do filtro da busca: na visão Produto, é o domínio aberto.
//   visão    ?modo=camadas|dominios|completa (padrão camadas) &plat=1 &lib=<id>
//   ficha    ?aba=produto|tecnico (só com sel; ausente = Produto se o nó tem, senão Técnico)
// Valores padrão ficam fora da URL. Sem roteador: URLSearchParams + history.

export type ViewState = {
  focus: string | null
  sel: string | null
  types: Set<string>
  gcp: string
  flow: boolean
  runtime: boolean
  hl: string
  doc: string | null
  sec: string | null
  q: string
  tipo: string | null
  dominio: string | null
  view: ViewName
  /** Visão geral: Por camada / Por domínio (view.json) ou completa (nodes.json). */
  modo: ViewModo
  /** "Mostrar plataforma" na visão por camada/domínio. */
  plat: boolean
  /** "Quem usa a lib X" (id da lib do view.json). */
  lib: string | null
  /** Aba da ficha escolhida pela pessoa; null = padrão do nó (Produto se existir). */
  aba: ViewAba | null
}

export type ViewName = 'grafo' | 'saude' | 'produto'
const VIEWS = new Set<string>(['saude', 'produto'])
export type ViewModo = 'camadas' | 'dominios' | 'completa'
export type ViewAba = 'produto' | 'tecnico'
const ABAS = new Set<string>(['produto', 'tecnico'])

/** Aba aberta na ficha: Produto quando o nó tem e a pessoa não escolheu Técnico. */
export function abaFor(aba: ViewAba | null, temProduto: boolean): ViewAba {
  return temProduto && aba !== 'tecnico' ? 'produto' : 'tecnico'
}
/**
 * Troca de tela. `dominio` é a mesma chave do filtro da busca: ao sair da visão Produto, o domínio
 * aberto nela não fica preso como filtro (o Voltar ainda o traz, pelo histórico). Entrar no Produto
 * abre a lista. Entre Grafo e Saúde o filtro da busca fica.
 */
export function trocarVisao(s: Pick<ViewState, 'view' | 'dominio'>, view: ViewName): Pick<ViewState, 'view' | 'dominio'> {
  if (view === 'produto') return { view, dominio: null }
  return { view, dominio: s.view === 'produto' ? null : s.dominio }
}
/** Aba escolhida → valor de `aba` na URL: a aba padrão do nó não vai à URL (`null`). */
export function abaGravada(tab: ViewAba, temProduto: boolean): ViewAba | null {
  return tab === abaFor(null, temProduto) ? null : tab
}
export const DEFAULT_MODO: ViewModo = 'camadas'
const MODOS = new Set<string>(['camadas', 'dominios', 'completa'])

/**
 * Seleção que só a visão completa desenha: nó fora do view.json (ex.: lib, conceito) fora do
 * Focus. `viewIds` null = view.json ainda carregando (decide quando chegar, não antes).
 */
export function selectionNeedsCompleta(
  s: Pick<ViewState, 'sel' | 'focus' | 'modo'>,
  viewIds: ReadonlySet<string> | null,
): boolean {
  return !!s.sel && !s.focus && s.modo !== 'completa' && viewIds !== null && !viewIds.has(s.sel)
}

/**
 * Seleciona um nó desenhável no grafo (busca, lista do domínio, link): liga o tipo dele, sai do
 * Focus que não o contém, vai para a completa se só ela o desenha, e a aba volta ao padrão do nó
 * (`extra` ainda pode fixar uma). Vindo do Produto, `trocarVisao` solta o domínio (filtro da busca).
 */
export function selecionarNo(
  s: ViewState,
  no: { id: string; type: string },
  ctx: { validTypes: ReadonlySet<string>; dentroDoFoco: boolean; viewIds: ReadonlySet<string> | null },
  extra: Partial<ViewState> = {},
): ViewState {
  const types = s.types.has(no.type) || !ctx.validTypes.has(no.type) ? s.types : new Set([...s.types, no.type])
  const focus = s.focus && !ctx.dentroDoFoco ? null : s.focus
  const modo: ViewModo = selectionNeedsCompleta({ sel: no.id, focus, modo: s.modo }, ctx.viewIds) ? 'completa' : s.modo
  return { ...s, aba: null, ...extra, types, sel: no.id, focus, modo, ...trocarVisao(s, 'grafo') }
}

export type ViewDefaults = {
  types: ReadonlySet<string>
  /** Tipos aceitos em `types=` (o resto é ignorado). */
  validTypes: ReadonlySet<string>
  /** Só arestas de fluxo por padrão (padrão: true). */
  flow?: boolean
}

export const DEFAULT_GCP = '*'

export function defaultViewState(d: ViewDefaults): ViewState {
  return {
    focus: null,
    sel: null,
    types: new Set(d.types),
    gcp: DEFAULT_GCP,
    flow: d.flow ?? true,
    runtime: true,
    hl: '',
    doc: null,
    sec: null,
    q: '',
    tipo: null,
    dominio: null,
    view: 'grafo',
    modo: DEFAULT_MODO,
    plat: false,
    lib: null,
    aba: null,
  }
}

function flag(raw: string | null, fallback: boolean): boolean {
  if (raw === '0' || raw === 'false') return false
  if (raw === '1' || raw === 'true') return true
  return fallback
}

function sameSet(a: ReadonlySet<string>, b: ReadonlySet<string>): boolean {
  if (a.size !== b.size) return false
  for (const v of a) if (!b.has(v)) return false
  return true
}

export function parseViewState(search: string, d: ViewDefaults): ViewState {
  const q = new URLSearchParams(search)
  const base = defaultViewState(d)
  const typesRaw = q.get('types')
  let types = base.types
  if (typesRaw !== null) {
    const picked = new Set(
      typesRaw
        .split(',')
        .map((t) => t.trim())
        .filter((t) => d.validTypes.has(t)),
    )
    if (picked.size > 0) types = picked
  }
  const text = (k: string) => {
    const v = q.get(k)
    return v && v.trim() ? v.trim() : null
  }
  const focus = text('focus')
  const sel = text('sel') ?? focus
  const aba = q.get('aba') ?? ''
  return {
    focus,
    sel,
    types,
    gcp: text('gcp') ?? DEFAULT_GCP,
    flow: flag(q.get('flow'), base.flow),
    runtime: flag(q.get('runtime'), base.runtime),
    hl: q.get('hl') ?? '',
    doc: text('doc'),
    sec: text('doc') ? text('sec') : null,
    q: q.get('q') ?? '',
    tipo: text('tipo'),
    dominio: text('dominio'),
    view: VIEWS.has(q.get('view') ?? '') ? (q.get('view') as ViewName) : 'grafo',
    modo: MODOS.has(q.get('modo') ?? '') ? (q.get('modo') as ViewModo) : DEFAULT_MODO,
    plat: flag(q.get('plat'), false),
    lib: text('lib'),
    aba: sel && ABAS.has(aba) ? (aba as ViewAba) : null,
  }
}

/** Query string (com `?`, ou vazia) para o estado; padrões omitidos, ordem estável. */
export function serializeViewState(s: ViewState, d: ViewDefaults): string {
  const q = new URLSearchParams()
  if (s.focus) q.set('focus', s.focus)
  if (s.sel && s.sel !== s.focus) q.set('sel', s.sel)
  if (!sameSet(s.types, d.types)) q.set('types', [...s.types].sort().join(','))
  if (s.gcp && s.gcp !== DEFAULT_GCP) q.set('gcp', s.gcp)
  if (s.flow !== (d.flow ?? true)) q.set('flow', s.flow ? '1' : '0')
  if (!s.runtime) q.set('runtime', '0')
  if (s.hl) q.set('hl', s.hl)
  if (s.doc) {
    q.set('doc', s.doc)
    if (s.sec) q.set('sec', s.sec)
  }
  if (s.q) q.set('q', s.q)
  if (s.tipo) q.set('tipo', s.tipo)
  if (s.dominio) q.set('dominio', s.dominio)
  if (s.view !== 'grafo') q.set('view', s.view)
  if (s.modo !== DEFAULT_MODO) q.set('modo', s.modo)
  if (s.plat) q.set('plat', '1')
  if (s.lib) q.set('lib', s.lib)
  if (s.aba && s.sel) q.set('aba', s.aba)
  const out = q.toString()
  return out ? `?${out}` : ''
}
