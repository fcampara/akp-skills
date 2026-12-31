// Arquivo de produto `docs/produto/<slug>.md` (SPEC §2, CONTRATO §1) → blocos da aba Produto.
// Puro, sem React. Blocos localizados pelo título H2 literal, não pela posição.
// Fora do contrato → { ok: false } e a aba mostra o documento inteiro (MarkdownView).
//
// Paridade estrita com skills/akp-knowledge/scripts/produto_doc.py (CONTRATO §4): lê como o
// `parse`/`summary` de lá (frontmatter, quebras de linha, cerca, título H2, tabela, cabeçalho
// exato, separador com 3+ hífens, Validação exata, linha `Estado:`, última célula da divergência,
// `validado_por` escalar com strip, espaço do `str.isspace`). O que o `check` de lá recusa no
// formato (bloco faltando, repetido, fora de ordem, Divergências fora do lugar, cabeçalho fora
// do contrato, arquivo grande) aqui cai no fallback. Prova: fixtures/paridade (mesmos .md, resumo
// e recusa gerados pelo python com gerar_esperado.py). O frontmatter usa a lib `yaml` (1.2) e
// espelha o que o `load_yaml` de lá recusa: tag explícita (nó com tag, CONTRATO §2 19h55/20h35),
// mais de 100 níveis de coleção (21h40), data impossível sem aspas, caractere fora do NON_PRINTABLE, âncora repetida, chave que é lista
// ou mapa, merge de algo que não é mapa. Os desvios que ficam são só os da tabela do CONTRATO §4
// (BOM no loader, tab depois do `:`, dois `<<`, Divergências com mais de MAX_COLUNAS_TABELA
// colunas etc.). Parser de tabela à mão, e não remark-gfm, porque a aba precisa das células cruas
// (ID, Validação) e não de HTML. Sem regex com retrocesso em linha de entrada.
import { isAlias, isMap, isNode, isPair, isSeq, parseDocument, visit } from 'yaml'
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

/**
 * Espaço do `str.isspace`/`str.strip()`/`\s` do python. O `trim` e o `\s` do JS diferem: tiram
 * U+FEFF (BOM) e não tiram \x1c-\x1f nem \x85.
 */
const ESPACO_PY =
  '\t\n\v\f\r\x1c\x1d\x1e\x1f \x85\xa0\u1680\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a\u2028\u2029\u202f\u205f\u3000'
/** Quebras do `str.splitlines()` do python (depois de `\r\n` e `\r` virarem `\n`). */
const QUEBRA_PY = /[\n\v\f\x1c\x1d\x1e\x85\u2028\u2029]/

/** Tira do começo e do fim só os caracteres de `chars` (o `str.strip(chars)` do python). */
function stripChars(s: string, chars: string): string {
  let a = 0
  let b = s.length
  while (a < b && chars.includes(s[a])) a++
  while (b > a && chars.includes(s[b - 1])) b--
  return s.slice(a, b)
}
const stripPy = (s: string) => stripChars(s, ESPACO_PY)
const rstripPy = (s: string) => {
  let b = s.length
  while (b > 0 && ESPACO_PY.includes(s[b - 1])) b--
  return s.slice(0, b)
}
const ehEspacoPy = (c: string) => c.length === 1 && ESPACO_PY.includes(c)

/** Como `_clean_header`: sem `*` e sem crase, com strip (acento, caixa e `_` contam). */
const limparCabecalho = (s: string) => stripPy(s.replace(/[*`]/g, ''))

/** `RULE_HEADERS` e `DOUBT_HEADERS` de produto_doc.py: cabeçalho exato, na ordem, sem coluna a mais. */
const COLS_REGRAS = ['ID', 'Regra', 'Evidência', 'Confiança', 'Validação']
const COLS_DUVIDAS = ['ID', 'Pergunta', 'Por que importa', 'Origem']

type Table = { header: string[]; rows: string[][]; cortadas: number; before: string[]; after: string[] }

/** Células de uma linha `| a | b |` (aceita `\|` dentro da célula), no máximo `max`. */
export function splitRow(line: string, max = MAX_COLUNAS_TABELA): string[] {
  let s = stripPy(line)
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
      cells.push(stripPy(cur))
      cur = ''
      if (cells.length >= max) return cells
    } else cur += c
  }
  cells.push(stripPy(cur))
  return cells.slice(0, max)
}

const SEPARADOR_CELULA = /^:?-{3,}:?$/
/**
 * Como `is_separator`: toda célula com 3+ hífens e dois-pontos opcionais, sem teto de colunas
 * (uma célula ruim depois da 12ª também recusa). Percorre a linha uma vez, sem guardar as células.
 */
function isSeparator(line: string): boolean {
  let s = stripPy(line)
  if (s.startsWith('|')) s = s.slice(1)
  if (s.endsWith('|') && !s.endsWith('\\|')) s = s.slice(0, -1)
  let ini = 0
  for (let i = 0; i <= s.length; i++) {
    if (i < s.length && (s[i] !== '|' || s[i - 1] === '\\')) continue
    if (!SEPARADOR_CELULA.test(stripPy(s.slice(ini, i)))) return false
    ini = i + 1
  }
  return true
}
const isTableLine = (line: string) => stripPy(line).startsWith('|')

/** Primeira tabela GFM do bloco (cabeçalho + separador + linhas), com o texto antes e depois. */
function firstTable(lines: string[]): Table | null {
  for (let i = 0; i + 1 < lines.length; i++) {
    if (!isTableLine(lines[i]) || !isSeparator(lines[i + 1])) continue
    let end = i + 2
    while (end < lines.length && isTableLine(lines[end])) end++
    const body = lines.slice(i + 2, end)
    return {
      // Uma coluna além do teto: o chamador sabe que o cabeçalho passou (python não corta).
      header: splitRow(lines[i], MAX_COLUNAS_TABELA + 1),
      rows: body.slice(0, MAX_LINHAS_TABELA).map((l) => splitRow(l)),
      cortadas: Math.max(0, body.length - MAX_LINHAS_TABELA),
      before: lines.slice(0, i),
      after: lines.slice(end),
    }
  }
  return null
}

/** `table.headers == RULE_HEADERS` do python: mesmo número de colunas, cada uma igual depois da limpeza. */
const sameCols = (header: string[], want: string[]) =>
  header.length === want.length && want.every((w, i) => limparCabecalho(header[i]) === w)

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

/** Como `cells.get("Validação").strip() in VALIDACOES`: valor exato (caixa, acento e sem negrito). */
function toValidacao(cell: string): ValidacaoRegra | null {
  const v = stripPy(cell)
  return VALIDACOES.find((x) => x === v) ?? null
}

/** Espelha `ESTADOS` de produto_doc.py. */
const ESTADOS_DIGITADOS = new Set<string>(['inferido', 'parcial', 'validado'])

/**
 * Espelha `ESTADO_LINE` de produto_doc.py (`\s` do python, IGNORECASE com Unicode: `ſ` casa `s`);
 * o valor sai com strip no código.
 */
const ESTADO_LINE = new RegExp(
  `^[${ESPACO_PY}*_>-]*estado[*_]*[${ESPACO_PY}]*:[${ESPACO_PY}]*[*_]*[${ESPACO_PY}]*([\\s\\S]*)$`,
  'iu',
)
/** `[\wÀ-ÿ]+` do python: letra, número, `_` e o bloco À-ÿ inteiro (inclui × e ÷). */
const PALAVRA_PY = /^[\p{L}\p{N}_\u00C0-\u00FF]+/u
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
        const palavra = (PALAVRA_PY.exec(stripChars(e[1], '*_ `'))?.[0] ?? '').toLowerCase()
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
  if (!line.startsWith(marcador) || !ehEspacoPy(line.charAt(marcador.length))) return null
  const t = stripPy(line.slice(marcador.length))
  let fim = t.length
  while (fim > 0 && t[fim - 1] === '#') fim--
  return rstripPy(t.slice(0, fim)) || null
}

/** Espelha `FENCE` de produto_doc.py: qualquer linha que abre com ``` ou ~~~ liga/desliga a cerca. */
const CERCA = new RegExp(`^[${ESPACO_PY}]*(?:\`\`\`|~~~)`)

/**
 * Valor sem aspas que o resolvedor do PyYAML lê como data (`timestamp`): só a data com 4-2-2
 * dígitos, ou data com hora. Âncoras e sem quantificador aninhado (linear).
 * São duas regex porque lá também são duas: a do resolvedor (`Resolver`, decide se é data; data
 * sem hora exige 2 dígitos) e a do construtor (`timestamp_regexp`, separa as partes; aceita 1
 * dígito). Juntar numa só mudaria o caso `2024-1-5` (texto para o resolvedor).
 */
const DATA_PY =
  /^(?:\d{4}-\d\d-\d\d|\d{4}-\d\d?-\d\d?(?:[Tt]|[ \t]+)\d\d?:\d\d:\d\d(?:\.\d*)?(?:[ \t]*(?:Z|[-+]\d\d?(?::\d\d)?))?)$/
/** Partes da data como o `timestamp_regexp` do construtor do PyYAML. */
const DATA_PY_PARTES = /^(\d{4})-(\d\d?)-(\d\d?)(?:(?:[Tt]|[ \t]+)(\d\d?):(\d\d):(\d\d)(?:\.\d*)?(?:[ \t]*(?:Z|[-+](\d\d?)(?::(\d\d))?))?)?$/

/**
 * Data que o `datetime` do python recusa (ValueError no `safe_load`): ano 0, mês fora de 1-12,
 * dia fora do mês, hora/minuto/segundo fora da faixa, fuso de 24 h ou mais.
 */
export function dataImpossivelPy(valor: string): boolean {
  if (!DATA_PY.test(valor)) return false
  const m = DATA_PY_PARTES.exec(valor)
  if (!m) return false
  const [ano, mes, dia] = [m[1], m[2], m[3]].map(Number)
  const bissexto = (ano % 4 === 0 && ano % 100 !== 0) || ano % 400 === 0
  const diasNoMes = [31, bissexto ? 29 : 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][mes - 1]
  if (ano < 1 || diasNoMes === undefined || dia < 1 || dia > diasNoMes) return true
  if (m[4] === undefined) return false
  if (Number(m[4]) > 23 || Number(m[5]) > 59 || Number(m[6]) > 59) return true
  return m[7] !== undefined && Number(m[7]) * 60 + Number(m[8] ?? 0) >= 24 * 60
}

/**
 * Teto de aninhamento do frontmatter de produto (CONTRATO §2, adendo 21h40): níveis de coleção
 * (mapa ou lista, bloco ou fluxo), a raiz conta 1, como os `MappingStart`/`SequenceStart` abertos
 * na varredura de eventos de lá. Acima → fallback, igual ao `produto-frontmatter-invalido`.
 */
export const MAX_NIVEIS_FRONTMATTER = 100

/**
 * Uma visita só para tag YAML explícita e teto de aninhamento; para no primeiro acerto.
 * Tag (`!x`, `!!int`, `!<…>`, CONTRATO §2 19h55/20h35): a lib `yaml` só põe `tag` no nó quando
 * ela está no texto, como os eventos do `yaml.parse` de lá; pega tag depois de âncora, em chave
 * `?`, em qualquer indentação. Nível: coleções no caminho + 1 (o caminho tem no máximo
 * ~2 × MAX_NIVEIS_FRONTMATTER itens antes do corte). Alias não abre nível, como lá.
 */
function tagOuAninhamentoRecusado(doc: ReturnType<typeof parseDocument>): boolean {
  let recusa = false
  visit(doc, (_, node, path) => {
    if (isNode(node) && !isAlias(node) && node.tag !== undefined) recusa = true
    else if (isMap(node) || isSeq(node)) {
      let nivel = 1
      for (const ancestral of path) if (isMap(ancestral) || isSeq(ancestral)) nivel++
      if (nivel > MAX_NIVEIS_FRONTMATTER) recusa = true
    }
    return recusa ? visit.BREAK : undefined
  })
  return recusa
}
/** Fora do `NON_PRINTABLE` do `Reader` do PyYAML (ReaderError no texto todo do frontmatter). */
const NAO_IMPRIMIVEL_PY = /[^\t\n\r\x20-\x7e\x85\xa0-\ufffd]/

/** Âncora repetida (ComposerError lá) ou chave que é lista/mapa, direta ou por alias (lá: unhashable). */
function estruturaRecusadaPy(doc: ReturnType<typeof parseDocument>): boolean {
  const ancoras = new Set<string>()
  let recusa = false
  visit(doc, (_, node) => {
    if (isPair(node)) {
      const chave = isAlias(node.key) ? node.key.resolve(doc) : node.key
      if (isMap(chave) || isSeq(chave)) recusa = true
    } else if (isNode(node) && !isAlias(node) && node.anchor !== undefined) {
      if (ancoras.has(node.anchor)) recusa = true
      ancoras.add(node.anchor)
    }
    return recusa ? visit.BREAK : undefined
  })
  return recusa
}

/**
 * Frontmatter como o `load_yaml` (`yaml.safe_load`) do produto_doc.py: chave repetida vale a
 * última (sem `uniqueKeys` o yaml joga DUPLICATE_KEY) e `<<` mescla o mapa. Tag explícita, mais de
 * MAX_NIVEIS_FRONTMATTER níveis de coleção, YAML com erro, data impossível sem aspas, caractere fora do NON_PRINTABLE, âncora repetida, chave
 * lista/mapa ou `<<` de algo que não é mapa → `null` (lá: `produto-frontmatter-invalido`, produto
 * não conferido). Diferenças que ficam: as da tabela do CONTRATO §4 (ex.: dois `<<` no mesmo
 * mapa, tab depois do `:`).
 */
function lerFrontmatter(texto: string): Record<string, unknown> | null {
  if (NAO_IMPRIMIVEL_PY.test(texto)) return null
  const doc = parseDocument(texto, { uniqueKeys: false, merge: true })
  if (doc.errors.length > 0) return null
  if (tagOuAninhamentoRecusado(doc) || estruturaRecusadaPy(doc)) return null
  let dataRuim = false
  visit(doc, {
    Scalar(_, node) {
      // Sem tag (recusada acima), só o valor sem aspas passa pelo resolvedor de data de lá.
      if (node.type === 'PLAIN' && typeof node.value === 'string' && dataImpossivelPy(node.value)) {
        dataRuim = true
        return visit.BREAK
      }
    },
  })
  if (dataRuim) return null
  try {
    const data = doc.toJS() as unknown
    return data && typeof data === 'object' && !Array.isArray(data) ? (data as Record<string, unknown>) : {}
  } catch {
    return null // `<<: 5`, `<<: [5]`, `<<: *lista` (lá ConstructorError) e alias que não resolve
  }
}

/**
 * Linhas e frontmatter como o `parse` de produto_doc.py: `splitlines()`; frontmatter só quando a
 * 1ª linha, com strip, é `---` (BOM não é espaço lá) e há outra `---` depois; YAML que não é mapa
 * fica vazio e o corpo começa depois do fechamento; YAML inválido → `frontmatter: null`.
 */
function linhasEFrontmatter(raw: string): { frontmatter: Record<string, unknown> | null; linhas: string[] } {
  const linhas = raw.split(QUEBRA_PY)
  if (linhas.at(-1) === '') linhas.pop() // `splitlines` não cria a linha vazia depois da última quebra
  if (linhas.length === 0 || stripPy(linhas[0]) !== '---') return { frontmatter: {}, linhas }
  let fim = 1
  while (fim < linhas.length && stripPy(linhas[fim]) !== '---') fim++
  if (fim >= linhas.length) return { frontmatter: {}, linhas }
  return { frontmatter: lerFrontmatter(linhas.slice(1, fim).join('\n')), linhas: linhas.slice(fim + 1) }
}

/** Separa o corpo em blocos por H2, ignorando títulos dentro de bloco de código. */
function splitBlocks(linhas: string[]): { titulo: string; blocks: { titulo: string; lines: string[] }[] } {
  const blocks: { titulo: string; lines: string[] }[] = []
  let titulo = ''
  let current: { titulo: string; lines: string[] } | null = null
  let naCerca = false
  for (const line of linhas) {
    if (CERCA.test(line)) naCerca = !naCerca
    else if (!naCerca) {
      const h2 = tituloDe(line, '##')
      if (h2) {
        current = { titulo: h2, lines: [] }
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
  return stripPy(String(v)) || null
}

/**
 * Como `_last_cell` de produto_doc.py: última célula não vazia de `dict(zip(cabeçalho, células))`.
 * Cabeçalho repetido (depois da limpeza) fica uma chave só, na 1ª posição, com a última célula.
 */
function ultimaCelula(cells: string[], header: string[]): string {
  const porColuna = new Map<string, string>()
  header.forEach((h, i) => porColuna.set(limparCabecalho(h), cells[i] ?? ''))
  return [...porColuna.values()].filter((c) => stripPy(c) !== '').at(-1) ?? ''
}

/** Tamanho em code points (o `len` do python); o `length` do JS conta emoji como 2. */
function codePoints(s: string): number {
  let n = s.length
  for (let i = 0; i + 1 < s.length; i++) {
    const c = s.charCodeAt(i)
    if (c >= 0xd800 && c <= 0xdbff) {
      const d = s.charCodeAt(i + 1)
      if (d >= 0xdc00 && d <= 0xdfff) {
        n--
        i++
      }
    }
  }
  return n
}

const MUITO_GRANDE = { ok: false as const, reason: `arquivo maior que ${MAX_PRODUTO_CHARS} caracteres` }

export function parseProduto(original: string): ProdutoParse {
  // Teto antes de qualquer cópia: cada code point depois do `\r\n` → `\n` usa no máximo 2 unidades
  // UTF-16 (par substituto ou `\r\n`, nunca os dois), então acima de 2× o teto em unidades o texto
  // passa do teto de qualquer jeito.
  if (original.length > 2 * MAX_PRODUTO_CHARS) return MUITO_GRANDE
  // Quebra de linha universal, como o produto_doc.py (`\r\n` e `\r` sozinho viram `\n`); o teto
  // vale depois, em code points, como o `len(text)` de lá.
  const raw = original.replace(/\r\n?/g, '\n')
  if (raw.length > MAX_PRODUTO_CHARS && codePoints(raw) > MAX_PRODUTO_CHARS) return MUITO_GRANDE
  const { frontmatter, linhas } = linhasEFrontmatter(raw)
  // Como o `check` (`produto-frontmatter-invalido`, CONTRATO §2 18h05): o produto não é conferido.
  if (!frontmatter) return { ok: false, reason: 'frontmatter YAML inválido' }
  const { titulo, blocks } = splitBlocks(linhas)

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
  // Como o `check`: os 7 na ordem do contrato (posição entre todos os H2) e Divergências entre
  // Dúvidas e Validação.
  const ordem = blocks.map((b) => b.titulo)
  const pos = BLOCOS_PRODUTO.map((t) => ordem.indexOf(t))
  if (pos.some((p, i) => i > 0 && p < pos[i - 1])) return { ok: false, reason: 'blocos fora da ordem do contrato' }
  const posDiv = ordem.indexOf(BLOCO_DIVERGENCIAS)
  if (posDiv >= 0 && !(pos[5] < posDiv && posDiv < pos[6]))
    return { ok: false, reason: `"## ${BLOCO_DIVERGENCIAS}" fora do lugar (entre Dúvidas e Validação)` }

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
  // Lá não há teto de colunas; aqui as linhas param em MAX_COLUNAS_TABELA, então a contagem
  // só vale com o cabeçalho dentro dele.
  if (tDiv && tDiv.header.length > MAX_COLUNAS_TABELA)
    return { ok: false, reason: `tabela de divergências com mais de ${MAX_COLUNAS_TABELA} colunas` }
  const divergenciasPendentes = tDiv
    ? tDiv.rows.filter((c) => stripChars(ultimaCelula(c, tDiv.header), '`*_ ').toLowerCase() === 'pendente').length
    : 0

  const validacao = toValidacaoBloco(byTitle.get('Validação')!)
  // Mesmo `fm_str` do estado: lista ou mapa no frontmatter não conta como "validado por".
  const validadoPor = fmEscalar(frontmatter, 'validado_por') || validacao.validadoPor
  const validadoEm = fmEscalar(frontmatter, 'validado_em') || validacao.validadoEm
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
