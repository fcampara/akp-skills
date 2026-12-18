// Arquivo de produto `docs/produto/<slug>.md` (SPEC §2, CONTRATO §1) → blocos da aba Produto.
// Puro, sem React. Blocos localizados pelo título H2 literal, não pela posição.
// Fora do contrato → { ok: false } e a aba mostra o documento inteiro (MarkdownView).
//
// Espelha skills/akp-knowledge/scripts/produto_doc.py (árvore E1 9b1ac327) no que decide o
// estado e as contagens: linha `Estado:`, título H2, cerca de código, quebras de linha, última
// célula da divergência e `validado_por` com strip. Prova: fixtures/paridade (mesmos .md, resumo
// gerado pelo python). Divergências de propósito (leitura tolerante; o selo vem do view.json):
// cabeçalho de tabela sem acento/caixa ou com coluna extra, Validação sem acento/caixa,
// separador com 1 hífen e bloco repetido (aqui cai no fallback). Parser de tabela à mão, e não
// remark-gfm, porque a aba precisa das células cruas (ID, Validação) e não de HTML.
// Sem regex com retrocesso em linha de entrada: o arquivo vem do corpus.
import { fmText, splitFrontmatter } from './docs'
import { normalizeText } from './search'
import type { ProdutoEstado } from '../types'

export const BLOCOS_PRODUTO = [
  'O que é',
  'Quem usa',
  'O que atende',
  'Regras de negócio',
  'O que não faz',
  'Dúvidas para produto',
  'Validação',
] as const
export type BlocoProduto = (typeof BLOCOS_PRODUTO)[number]
/** Opcional, entre "Dúvidas para produto" e "Validação" (só depois de uma reanálise). */
export const BLOCO_DIVERGENCIAS = 'Divergências da reanálise'

/** Tetos de entrada (o arquivo vem do corpus; cada linha vira item na tela). */
export const MAX_PRODUTO_CHARS = 300_000
export const MAX_LINHAS_TABELA = 500
export const MAX_COLUNAS_TABELA = 12

export type Confianca = '🟢' | '🟡' | '🔴'
export const CONFIANCA_TEXTO: Record<Confianca, string> = {
  '🟢': 'confirmado no código',
  '🟡': 'inferido',
  '🔴': 'não encontrado',
}
export type ValidacaoRegra = 'Inferido' | 'Confirmado' | 'Corrigido' | 'Obsoleta'
const VALIDACOES: ValidacaoRegra[] = ['Inferido', 'Confirmado', 'Corrigido', 'Obsoleta']

export type ProdutoRegra = {
  id: string
  regra: string
  evidencia: string
  confianca: Confianca | null
  /** Texto depois do ícone de confiança, sem parênteses (ex.: "o efeito exato não foi lido"). */
  confiancaNota: string
  /** null = valor fora de Inferido/Confirmado/Corrigido/Obsoleta (o lint acusa). */
  validacao: ValidacaoRegra | null
  validacaoTexto: string
}

export type ProdutoDuvida = { id: string; pergunta: string; porQue: string; origem: string }

export type ProdutoValidacao = {
  /** Linha `Estado:` do bloco, quando traz inferido|parcial|validado. */
  estado: ProdutoEstado | null
  validadoPor: string | null
  validadoEm: string | null
  comentarios: string | null
  /** Linhas do bloco que não são Estado/Validado por/Validado em/Comentários. */
  resto: string
}

export type ProdutoDoc = {
  titulo: string
  /** Markdown de cada bloco de texto (sem o título H2). */
  blocos: Record<BlocoProduto, string>
  regras: ProdutoRegra[]
  /** Texto do bloco de regras fora da tabela. */
  regrasResto: string
  duvidas: ProdutoDuvida[]
  duvidasResto: string
  /** null = bloco ausente. */
  divergencias: string | null
  divergenciasPendentes: number
  validacao: ProdutoValidacao
  /** Seções H2 fora do contrato, na ordem (mostradas no fim). */
  extras: { titulo: string; md: string }[]
  /** Linhas cortadas pelo teto em cada tabela (0 = nada cortado). */
  cortadas: { regras: number; duvidas: number }
  /** Estado do arquivo: linha `Estado:` do bloco Validação ou derivado das regras. */
  estado: ProdutoEstado
  /** Quem confirmou (frontmatter `validado_por`, senão bloco Validação). */
  validadoPor: string | null
  validadoEm: string | null
}

export type ProdutoParse = { ok: true; doc: ProdutoDoc } | { ok: false; reason: string }

const nfc = (s: string) => s.normalize('NFC')
/** Cabeçalho de coluna comparável: sem acento, minúsculo, sem marcação. */
const colKey = (s: string) => normalizeText(s.replace(/[*_`]/g, '')).replace(/\s+/g, ' ').trim()

const COLS_REGRAS = ['id', 'regra', 'evidencia', 'confianca', 'validacao']
const COLS_DUVIDAS = ['id', 'pergunta', 'por que importa', 'origem']

type Table = { header: string[]; rows: string[][]; cortadas: number; before: string[]; after: string[] }

/** Células de uma linha `| a | b |` (aceita `\|` dentro da célula). */
export function splitRow(line: string): string[] {
  let s = line.trim()
  if (s.startsWith('|')) s = s.slice(1)
  if (s.endsWith('|') && !s.endsWith('\\|')) s = s.slice(0, -1)
  const cells: string[] = []
  let cur = ''
  for (let i = 0; i < s.length; i++) {
    const c = s[i]
    if (c === '\\' && s[i + 1] === '|') {
      cur += '|'
      i++
    } else if (c === '|') {
      cells.push(cur.trim())
      cur = ''
      if (cells.length >= MAX_COLUNAS_TABELA) return cells
    } else cur += c
  }
  cells.push(cur.trim())
  return cells.slice(0, MAX_COLUNAS_TABELA)
}

/** Tira do começo e do fim só os caracteres de `chars` (o `str.strip(chars)` do python). */
function stripChars(s: string, chars: string): string {
  let a = 0
  let b = s.length
  while (a < b && chars.includes(s[a])) a++
  while (b > a && chars.includes(s[b - 1])) b--
  return s.slice(a, b)
}

const SEPARADOR_CELULA = /^:?-+:?$/
/** Linha separadora GFM: cada célula só hífens, com dois-pontos opcionais. Por célula (linear). */
const isSeparator = (line: string) => {
  const cells = splitRow(line)
  return cells.length > 0 && cells.every((c) => SEPARADOR_CELULA.test(c))
}
const isTableLine = (line: string) => line.trim().startsWith('|')

/** Primeira tabela GFM do bloco (cabeçalho + separador + linhas), com o texto antes e depois. */
function firstTable(lines: string[]): Table | null {
  for (let i = 0; i + 1 < lines.length; i++) {
    if (!isTableLine(lines[i]) || !isSeparator(lines[i + 1])) continue
    let end = i + 2
    while (end < lines.length && isTableLine(lines[end])) end++
    const body = lines.slice(i + 2, end)
    return {
      header: splitRow(lines[i]),
      rows: body.slice(0, MAX_LINHAS_TABELA).map(splitRow),
      cortadas: Math.max(0, body.length - MAX_LINHAS_TABELA),
      before: lines.slice(0, i),
      after: lines.slice(end),
    }
  }
  return null
}

const sameCols = (header: string[], want: string[]) =>
  header.length >= want.length && want.every((w, i) => colKey(header[i]) === w)

const joinMd = (lines: string[]) => lines.join('\n').trim()

function toConfianca(cell: string): { confianca: Confianca | null; nota: string } {
  const t = cell.trim()
  for (const c of Object.keys(CONFIANCA_TEXTO) as Confianca[]) {
    if (t.startsWith(c)) {
      const nota = t
        .slice(c.length)
        .trim()
        .replace(/^\((.*)\)$/s, '$1')
        .trim()
      return { confianca: c, nota }
    }
  }
  return { confianca: null, nota: t }
}

function toValidacao(cell: string): ValidacaoRegra | null {
  const k = colKey(cell)
  return VALIDACOES.find((v) => colKey(v) === k) ?? null
}

/** Espelha `ESTADOS` de produto_doc.py. */
const ESTADOS_DIGITADOS = new Set<string>(['inferido', 'parcial', 'validado'])

/** Espelha `ESTADO_LINE` de produto_doc.py (mesma regex); o valor sai com strip no código. */
const ESTADO_LINE = /^[\s*_>-]*estado[*_]*\s*:\s*[*_]*\s*([\s\S]*)$/i
/** Outras etiquetas do bloco (só para mostrar), sobre a linha normalizada e sem espaço inicial. */
const LINHA_VALIDACAO = /^(?:[-*+](?=\s))?[\s*]*(validado por|validado em|comentarios)[\s*]*:/

function toValidacaoBloco(lines: string[]): ProdutoValidacao {
  const out: ProdutoValidacao = { estado: null, validadoPor: null, validadoEm: null, comentarios: null, resto: '' }
  const resto: string[] = []
  let estadoLido = false
  for (const line of lines) {
    const e = ESTADO_LINE.exec(line)
    if (e) {
      // Como o produto_doc.py: vale a 1ª linha "Estado:", e só a 1ª palavra, em minúsculas
      // (fora de inferido|parcial|validado → derivado). As linhas seguintes não vão ao resto.
      if (!estadoLido) {
        estadoLido = true
        const palavra = (/^[\p{L}\p{N}_]+/u.exec(stripChars(e[1], '*_ `'))?.[0] ?? '').toLowerCase()
        out.estado = ESTADOS_DIGITADOS.has(palavra) ? (palavra as ProdutoEstado) : null
      }
      continue
    }
    const m = LINHA_VALIDACAO.exec(normalizeText(line).trimStart())
    if (!m) {
      resto.push(line)
      continue
    }
    // Valor com acento e caixa originais: mesma posição depois do primeiro ":".
    const raw = line.slice(line.indexOf(':') + 1).replace(/\*\*/g, '').trim()
    const value = raw.replace(/^["'`](.*)["'`]$/, '$1').trim() || null
    switch (m[1]) {
      case 'validado por':
        out.validadoPor = value
        break
      case 'validado em':
        out.validadoEm = value
        break
      default:
        out.comentarios = value
    }
  }
  out.resto = joinMd(resto)
  return out
}

/**
 * Estado derivado das linhas (CONTRATO §3): `inferido` sem nenhuma Confirmado/Corrigido;
 * `validado` com todas Confirmado/Corrigido/Obsoleta e `validado_por` preenchido; senão `parcial`.
 */
export function estadoDerivado(regras: Pick<ProdutoRegra, 'validacao'>[], validadoPor: string | null): ProdutoEstado {
  const ativas = regras.filter((r) => r.validacao !== 'Obsoleta')
  const confirmadas = ativas.filter((r) => r.validacao === 'Confirmado' || r.validacao === 'Corrigido').length
  if (confirmadas === 0) return 'inferido'
  if (confirmadas === ativas.length && validadoPor) return 'validado'
  return 'parcial'
}

/**
 * Título de `# X` / `## X` como `h2_title` de produto_doc.py: a linha começa no marcador, seguido
 * de espaço; sai sem `#` de fechamento. Operação de texto: regex com retrocesso travava em linha longa.
 */
export function tituloDe(line: string, marcador: '#' | '##'): string | null {
  if (!line.startsWith(marcador) || !/\s/.test(line.charAt(marcador.length))) return null
  const t = line.slice(marcador.length).trim()
  let fim = t.length
  while (fim > 0 && t[fim - 1] === '#') fim--
  return t.slice(0, fim).trimEnd() || null
}

/** Espelha `FENCE` de produto_doc.py: qualquer linha que abre com ``` ou ~~~ liga/desliga a cerca. */
const CERCA = /^\s*(?:```|~~~)/

/** Separa o corpo em blocos por H2, ignorando títulos dentro de bloco de código. */
function splitBlocks(body: string): { titulo: string; blocks: { titulo: string; lines: string[] }[] } {
  const blocks: { titulo: string; lines: string[] }[] = []
  let titulo = ''
  let current: { titulo: string; lines: string[] } | null = null
  let naCerca = false
  for (const line of body.split('\n')) {
    if (CERCA.test(line)) naCerca = !naCerca
    else if (!naCerca) {
      const h2 = tituloDe(line, '##')
      if (h2) {
        current = { titulo: nfc(h2), lines: [] }
        blocks.push(current)
        continue
      }
      const h1 = !current && !titulo ? tituloDe(line, '#') : null
      if (h1) {
        titulo = h1
        continue
      }
    }
    current?.lines.push(line)
  }
  return { titulo, blocks }
}

/** Como `fm_str` de produto_doc.py: só valor escalar, com strip; lista, mapa ou vazio → null. */
function fmEscalar(fm: Record<string, unknown>, key: string): string | null {
  const v = fm[key]
  if (v == null || typeof v === 'object') return null
  return String(v).trim() || null
}

/** Como `_last_cell` de produto_doc.py: última célula não vazia (até o número de colunas do cabeçalho). */
const ultimaCelula = (cells: string[], colunas: number) =>
  cells
    .slice(0, colunas)
    .filter((c) => c.trim() !== '')
    .at(-1) ?? ''

export function parseProduto(original: string): ProdutoParse {
  // Quebra de linha universal, como o produto_doc.py (`\r\n` e `\r` sozinho viram `\n`), antes do teto.
  const raw = original.replace(/\r\n?/g, '\n')
  if (raw.length > MAX_PRODUTO_CHARS) return { ok: false, reason: `arquivo maior que ${MAX_PRODUTO_CHARS} caracteres` }
  const { frontmatter, body } = splitFrontmatter(raw)
  const { titulo, blocks } = splitBlocks(body)

  const known = new Set<string>([...BLOCOS_PRODUTO, BLOCO_DIVERGENCIAS])
  const byTitle = new Map<string, string[]>()
  const extras: { titulo: string; md: string }[] = []
  for (const b of blocks) {
    if (!known.has(b.titulo)) {
      extras.push({ titulo: b.titulo, md: joinMd(b.lines) })
      continue
    }
    if (byTitle.has(b.titulo)) return { ok: false, reason: `bloco "## ${b.titulo}" repetido` }
    byTitle.set(b.titulo, b.lines)
  }
  const faltando = BLOCOS_PRODUTO.find((t) => !byTitle.has(t))
  if (faltando) return { ok: false, reason: `falta o bloco "## ${faltando}"` }

  const regrasLines = byTitle.get('Regras de negócio')!
  const tRegras = firstTable(regrasLines)
  if (tRegras && !sameCols(tRegras.header, COLS_REGRAS))
    return { ok: false, reason: 'tabela de regras fora do formato | ID | Regra | Evidência | Confiança | Validação |' }
  const regras: ProdutoRegra[] = (tRegras?.rows ?? []).map((c) => {
    const { confianca, nota } = toConfianca(c[3] ?? '')
    return {
      id: c[0] ?? '',
      regra: c[1] ?? '',
      evidencia: c[2] ?? '',
      confianca,
      confiancaNota: nota,
      validacao: toValidacao(c[4] ?? ''),
      validacaoTexto: c[4] ?? '',
    }
  })

  const duvidasLines = byTitle.get('Dúvidas para produto')!
  const tDuvidas = firstTable(duvidasLines)
  if (tDuvidas && !sameCols(tDuvidas.header, COLS_DUVIDAS))
    return { ok: false, reason: 'tabela de dúvidas fora do formato | ID | Pergunta | Por que importa | Origem |' }
  const duvidas: ProdutoDuvida[] = (tDuvidas?.rows ?? []).map((c) => ({
    id: c[0] ?? '',
    pergunta: c[1] ?? '',
    porQue: c[2] ?? '',
    origem: c[3] ?? '',
  }))

  const divLines = byTitle.get(BLOCO_DIVERGENCIAS)
  const tDiv = divLines ? firstTable(divLines) : null
  const divergenciasPendentes = tDiv
    ? tDiv.rows.filter((c) => stripChars(ultimaCelula(c, tDiv.header.length), '`*_ ').toLowerCase() === 'pendente')
        .length
    : 0

  const validacao = toValidacaoBloco(byTitle.get('Validação')!)
  const validadoPor = fmText(frontmatter, 'validado_por')?.trim() || validacao.validadoPor
  const validadoEm = fmText(frontmatter, 'validado_em')?.trim() || validacao.validadoEm
  const blocosMd = Object.fromEntries(BLOCOS_PRODUTO.map((t) => [t, joinMd(byTitle.get(t)!)])) as Record<
    BlocoProduto,
    string
  >

  return {
    ok: true,
    doc: {
      titulo,
      blocos: blocosMd,
      regras,
      regrasResto: tRegras ? joinMd([...tRegras.before, '', ...tRegras.after]) : joinMd(regrasLines),
      duvidas,
      duvidasResto: tDuvidas ? joinMd([...tDuvidas.before, '', ...tDuvidas.after]) : joinMd(duvidasLines),
      divergencias: divLines ? joinMd(divLines) : null,
      divergenciasPendentes,
      validacao,
      extras,
      cortadas: { regras: tRegras?.cortadas ?? 0, duvidas: tDuvidas?.cortadas ?? 0 },
      // Derivado só com o frontmatter, como o produto_doc.py; o bloco só serve para mostrar quem.
      estado: validacao.estado ?? estadoDerivado(regras, fmEscalar(frontmatter, 'validado_por')),
      validadoPor,
      validadoEm,
    },
  }
}
