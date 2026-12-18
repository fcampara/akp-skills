// Loader de graph/view.json (contrato v1, gerado pelo build_graph.py).
// A visão geral (Por camada / Por domínio) lê só este arquivo; visão completa,
// Focus e busca continuam em nodes.json/edges.json.
import type {
  ProdutoEstado,
  ViewData,
  ViewDominio,
  ViewDominioServico,
  ViewEdge,
  ViewNode,
  ViewProduto,
} from '../types'

export const VIEW_URL = '/knowledge/graph/view.json'
export const VIEW_SCHEMA_VERSION = 1
/** Comando mostrado quando o view.json não existe (mesmo padrão dos outros arquivos do grafo). */
export const VIEW_BUILD_COMMAND = 'build_graph.py --context <raiz>'

export type ViewLoad =
  | { status: 'ok'; data: ViewData }
  | { status: 'missing' }
  | { status: 'invalid'; reason: string }

const isObj = (v: unknown): v is Record<string, unknown> => !!v && typeof v === 'object' && !Array.isArray(v)
const str = (v: unknown): string => (typeof v === 'string' ? v : '')
const strOrNull = <T extends string>(v: unknown): T | null => (typeof v === 'string' && v ? (v as T) : null)
/** Contagem: inteiro >= 0 (qualquer outra coisa vira 0). */
const count = (v: unknown): number => (typeof v === 'number' && Number.isFinite(v) && v > 0 ? Math.floor(v) : 0)

const ESTADOS = new Set<string>(['inferido', 'parcial', 'validado'])
const estado = (v: unknown): ProdutoEstado | null => (typeof v === 'string' && ESTADOS.has(v) ? (v as ProdutoEstado) : null)

/** Tetos do bloco `dominios` (entrada externa: cada item vira linha de lista). */
export const MAX_DOMINIOS = 500
export const MAX_SERVICOS_POR_DOMINIO = 2000
export const MAX_CONCEITOS_POR_DOMINIO = 2000

/** `produto` do nó: sem `source` `.md` é tratado como ausente (null). */
function toProduto(raw: unknown): ViewProduto | null {
  if (!isObj(raw) || typeof raw.source !== 'string' || !/\.md$/i.test(raw.source)) return null
  return {
    source: raw.source,
    validacao: estado(raw.validacao) ?? 'inferido',
    regras: count(raw.regras),
    confirmadas: count(raw.confirmadas),
    duvidas: count(raw.duvidas),
    divergencias: count(raw.divergencias),
  }
}

function toDominioServico(raw: unknown): ViewDominioServico | null {
  if (!isObj(raw) || typeof raw.slug !== 'string' || !raw.slug) return null
  const produto = raw.produto === true
  return {
    slug: raw.slug,
    produto,
    validacao: produto ? estado(raw.validacao) ?? 'inferido' : null,
    regras: count(raw.regras),
    confirmadas: count(raw.confirmadas),
    duvidas: count(raw.duvidas),
  }
}

/** Bloco `dominios` (CONTRATO §3); ausente ou inválido → []. Ordenado por id. */
export function parseDominios(raw: unknown): ViewDominio[] {
  if (!Array.isArray(raw)) return []
  const out: ViewDominio[] = []
  for (const d of raw.slice(0, MAX_DOMINIOS)) {
    if (!isObj(d) || typeof d.id !== 'string' || !d.id) continue
    out.push({
      id: d.id,
      readme: typeof d.readme === 'string' && /\.md$/i.test(d.readme) ? d.readme : null,
      conceitos: Array.isArray(d.conceitos)
        ? d.conceitos.slice(0, MAX_CONCEITOS_POR_DOMINIO).filter((c): c is string => typeof c === 'string' && !!c)
        : [],
      servicos: Array.isArray(d.servicos)
        ? d.servicos
            .slice(0, MAX_SERVICOS_POR_DOMINIO)
            .map(toDominioServico)
            .filter((s): s is ViewDominioServico => !!s)
        : [],
    })
  }
  return out.sort((a, b) => (a.id < b.id ? -1 : a.id > b.id ? 1 : 0))
}

function toNode(raw: unknown): ViewNode | null {
  if (!isObj(raw) || typeof raw.id !== 'string' || !raw.id) return null
  const meta: Record<string, string> = {}
  if (isObj(raw.meta)) for (const [k, v] of Object.entries(raw.meta)) if (v != null && v !== '') meta[k] = String(v)
  const ficha: Record<string, string[]> = {}
  if (isObj(raw.ficha))
    for (const [k, v] of Object.entries(raw.ficha)) if (Array.isArray(v) && v.length) ficha[k] = v.map(String)
  const label = str(raw.label) || raw.id
  return {
    id: raw.id,
    label,
    full: str(raw.full) || label,
    kind: (str(raw.kind) || 'service') as ViewNode['kind'],
    camada: strOrNull(raw.camada),
    camada_fonte: strOrNull(raw.camada_fonte),
    classe: strOrNull(raw.classe),
    classe_fonte: strOrNull(raw.classe_fonte),
    dono: strOrNull(raw.dono),
    domain: str(raw.domain) || 'sem-dominio',
    status: strOrNull(raw.status),
    hidden: raw.hidden === true,
    source: str(raw.source),
    meta,
    ficha,
    produto: toProduto(raw.produto),
  }
}

/** Valida e normaliza o JSON cru; arestas para nós fora de `nodes` são descartadas. */
export function parseView(raw: unknown): ViewLoad {
  if (!isObj(raw)) return { status: 'invalid', reason: 'view.json não é um objeto' }
  if (raw.schema_version !== VIEW_SCHEMA_VERSION)
    return { status: 'invalid', reason: `schema_version ${String(raw.schema_version)} (esperado ${VIEW_SCHEMA_VERSION})` }
  if (!Array.isArray(raw.nodes) || !Array.isArray(raw.edges))
    return { status: 'invalid', reason: 'view.json sem nodes/edges' }
  const nodes = raw.nodes.map(toNode).filter((n): n is ViewNode => !!n)
  const ids = new Set(nodes.map((n) => n.id))
  const edges: ViewEdge[] = []
  for (const e of raw.edges) {
    if (!isObj(e) || typeof e.source !== 'string' || typeof e.target !== 'string') continue
    if (!ids.has(e.source) || !ids.has(e.target) || e.source === e.target) continue
    edges.push({
      id: str(e.id) || `${e.source}->${e.target}`,
      source: e.source,
      target: e.target,
      rel: str(e.rel),
      infra: e.infra === true,
    })
  }
  const libs = Array.isArray(raw.libs)
    ? raw.libs
        .filter(isObj)
        .filter((l) => typeof l.id === 'string')
        .map((l) => ({
          id: l.id as string,
          label: str(l.label) || (l.id as string),
          servicos: Array.isArray(l.servicos) ? l.servicos.map(String) : [],
        }))
    : []
  const stats = isObj(raw.stats) ? raw.stats : {}
  return {
    status: 'ok',
    data: {
      schema_version: VIEW_SCHEMA_VERSION,
      generated_at: str(raw.generated_at),
      nodes,
      edges,
      domains: Array.isArray(raw.domains) ? raw.domains.map(String).filter((d) => d !== 'sem-dominio') : [],
      libs,
      stats: {
        ...(stats as Partial<ViewData['stats']>),
        antes: Number(stats.antes) || 0,
        depois: Number(stats.depois) || nodes.length,
        visiveis_padrao: Number(stats.visiveis_padrao) || nodes.filter((n) => !n.hidden).length,
      },
      avisos: Array.isArray(raw.avisos) ? (raw.avisos.filter(isObj) as ViewData['avisos']) : [],
      dominios: parseDominios(raw.dominios),
    },
  }
}

/** Busca o view.json. 404 → `missing` (a visão geral mostra o comando para gerar). */
export async function loadView(fetcher: typeof fetch = fetch): Promise<ViewLoad> {
  let res: Response
  try {
    res = await fetcher(VIEW_URL)
  } catch {
    return { status: 'invalid', reason: 'falha de rede' }
  }
  if (res.status === 404) return { status: 'missing' }
  if (!res.ok) return { status: 'invalid', reason: `HTTP ${res.status}` }
  try {
    return parseView(await res.json())
  } catch {
    return { status: 'invalid', reason: 'view.json não é JSON válido' }
  }
}
