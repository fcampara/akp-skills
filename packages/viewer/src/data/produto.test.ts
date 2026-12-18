import { readdirSync, readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'
import {
  BLOCOS_PRODUTO,
  dataImpossivelPy,
  estadoDerivado,
  MAX_COLUNAS_TABELA,
  MAX_LINHAS_TABELA,
  MAX_NIVEIS_FRONTMATTER,
  MAX_PRODUTO_CHARS,
  parseProduto,
  splitRow,
  tituloDe,
  type ProdutoDoc,
  type ProdutoRegra,
} from './produto'

/** Casos de borda do viewer (Confirmado, Obsoleta, valor inválido, divergência). */
const casos = readFileSync(new URL('./fixtures/produto.casos.md', import.meta.url), 'utf8')
/** Cópia literal de skills/akp-knowledge/scripts/tests/fixtures/mini_docs/produto/alpha.md (Dev backend). */
const alphaBackend = readFileSync(new URL('./fixtures/produto.alpha.md', import.meta.url), 'utf8')

const ok = (raw: string): ProdutoDoc => {
  const r = parseProduto(raw)
  if (!r.ok) throw new Error(r.reason)
  return r.doc
}

/** Arquivo mínimo no contrato, com o corpo de cada bloco trocável. */
const minimo = (over: Partial<Record<string, string>> = {}, fm = '') => {
  const corpo: Record<string, string | undefined> = {
    'O que é': 'Faz x.',
    'Quem usa': '- Cliente',
    'O que atende': '- Compra',
    'Regras de negócio':
      '| ID | Regra | Evidência | Confiança | Validação |\n|---|---|---|---|---|\n| R1 | Quando a, b. | `a.ts:1` | 🟢 | Inferido |',
    'O que não faz': '- Preço',
    'Dúvidas para produto': '| ID | Pergunta | Por que importa | Origem |\n|---|---|---|---|\n| D1 | P? | Q | O |',
    // Divergências só entra quando passada, no lugar do contrato (entre Dúvidas e Validação).
    'Divergências da reanálise': undefined,
    Validação: '- Estado: inferido',
    ...over,
  }
  const blocos = Object.entries(corpo)
    .filter(([, v]) => v !== undefined)
    .map(([t, v]) => `## ${t}\n${v}\n`)
    .join('\n')
  return `---\nid: product:x\n${fm}---\n\n# x (produto)\n\n${blocos}`
}

const regras = (linhas: string[]) =>
  `| ID | Regra | Evidência | Confiança | Validação |\n|---|---|---|---|---|\n${linhas.join('\n')}`

describe('parseProduto: fixture alpha do backend', () => {
  it('lê os blocos, 2 regras Inferido, 1 dúvida, sem divergências: estado inferido', () => {
    const d = ok(alphaBackend)
    expect(d.titulo).toBe('alpha (produto)')
    expect(d.regras.map((r) => [r.id, r.confianca, r.validacao])).toEqual([
      ['RALPHA-01', '🟢', 'Inferido'],
      ['RALPHA-02', '🟡', 'Inferido'],
    ])
    expect(d.duvidas.map((q) => q.id)).toEqual(['DALPHA-01'])
    expect(d.divergencias).toBeNull()
    expect(d.divergenciasPendentes).toBe(0)
    expect(d.extras).toEqual([])
    expect(d.estado).toBe('inferido')
    expect(d.validadoPor).toBeNull()
  })
})

describe('parseProduto: fixture de casos de borda (SPEC §2)', () => {
  const doc = ok(casos)

  it('lê título e os 7 blocos pelo título H2', () => {
    expect(doc.titulo).toBe('alpha (produto)')
    expect(Object.keys(doc.blocos)).toEqual([...BLOCOS_PRODUTO])
    expect(doc.blocos['O que é']).toBe('Recebe o pedido de pagamento da loja e avisa quando o pagamento foi aceito.')
    expect(doc.blocos['Quem usa']).toContain('- Cliente da loja')
    expect(doc.blocos['O que atende']).toContain('| Pagamento do pedido |')
    expect(doc.blocos['O que não faz']).toContain('Calcular o preço')
    expect(doc.extras).toEqual([])
  })

  it('tabela de regras: id, texto, evidência, confiança com nota e validação', () => {
    expect(doc.regras.map((r) => r.id)).toEqual(['RALPHA-01', 'RALPHA-02', 'RALPHA-03', 'RALPHA-04'])
    expect(doc.regras[0]).toMatchObject({
      regra: 'Quando o pagamento é aceito, o pedido passa para **pago** e a loja é avisada.',
      evidencia: '`src/pay.ts:approve`',
      confianca: '🟢',
      confiancaNota: '',
      validacao: 'Inferido',
    })
    expect(doc.regras[1]).toMatchObject({
      confianca: '🟡',
      confiancaNota: 'só um lado da integração foi lido',
      validacao: 'Confirmado',
    })
    expect(doc.regras[2]).toMatchObject({ confianca: '🔴', validacao: 'Obsoleta' })
    // `\|` fica dentro da célula; valor fora da lista vira null e o texto original fica.
    expect(doc.regras[3]).toMatchObject({
      regra: 'Quando o valor passa do limite, o pagamento é dividido | em duas cobranças.',
      validacao: null,
      validacaoTexto: 'Talvez',
    })
    expect(doc.regrasResto).toBe('Regras que valem para o domínio inteiro ficam no README do domínio.')
  })

  it('dúvidas, divergências pendentes e bloco Validação', () => {
    expect(doc.duvidas).toEqual([
      {
        id: 'DALPHA-01',
        pergunta: 'O boleto ainda é aceito?',
        porQue: 'Define se RALPHA-03 volta a valer',
        origem: 'Apêndice da análise, item 2',
      },
    ])
    expect(doc.duvidasResto).toBe('Ver também: conceitos do domínio `payments`.')
    expect(doc.divergencias).toContain('Não encontrada na reanálise')
    expect(doc.divergenciasPendentes).toBe(1)
    expect(doc.validacao).toMatchObject({
      estado: null,
      validadoPor: null,
      validadoEm: null,
      comentarios: 'primeira rodada ainda não marcada.',
    })
    expect(doc.validacao.resto).toContain('Como confirmar')
    expect(doc.validacao.resto).not.toContain('Estado:')
  })

  it('sem linha Estado válida, o estado é derivado: 1 confirmada de 3 ativas → parcial', () => {
    expect(doc.estado).toBe('parcial')
    expect(doc.validadoPor).toBeNull()
    expect(doc.cortadas).toEqual({ regras: 0, duvidas: 0 })
  })
})

describe('parseProduto: estado e quem validou', () => {
  it('linha "Estado:" do bloco vence o derivado (mesma regra do build_view)', () => {
    const d = ok(minimo({ Validação: '- **Estado:** validado' }))
    expect(d.estado).toBe('validado')
    expect(d.validacao.estado).toBe('validado')
  })

  it('validado_por/validado_em do frontmatter vencem as linhas do bloco', () => {
    const d = ok(
      minimo(
        { Validação: '- Estado: validado\n- Validado por: Time X\n- Validado em: 2026-01-01' },
        'validado_por: "Produto Pagamentos"\nvalidado_em: 2026-12-20\n',
      ),
    )
    expect(d.validadoPor).toBe('Produto Pagamentos')
    expect(d.validadoEm).toBe('2026-12-20')
    expect(d.validacao.validadoPor).toBe('Time X')
  })

  it('"Estado:" só vence quando a 1ª palavra é inferido|parcial|validado (produto_doc.py)', () => {
    const naoValidado = ok(minimo({ Validação: '- Estado: não validado' }))
    expect(naoValidado.validacao.estado).toBeNull()
    expect(naoValidado.estado).toBe('inferido')
    expect(ok(minimo({ Validação: '- Estado: parcial (faltam 2)' })).estado).toBe('parcial')
  })

  it('vale a 1ª linha "Estado:" do bloco, mesmo inválida (produto_doc.py)', () => {
    expect(ok(minimo({ Validação: '- Estado: parcial\n- Estado: validado' })).estado).toBe('parcial')
    const invalidaPrimeiro = ok(minimo({ Validação: '- Estado: talvez\n- Estado: validado' }))
    expect(invalidaPrimeiro.validacao.estado).toBeNull()
    expect(invalidaPrimeiro.estado).toBe('inferido')
  })

  it('derivado usa só o validado_por do frontmatter: "Validado por" do bloco não fecha validado', () => {
    const todas = regras(['| R1 | Quando a, b. | `a.ts:1` | 🟢 | Confirmado |'])
    const soBloco = ok(minimo({ 'Regras de negócio': todas, Validação: '- Validado por: Time X' }))
    expect(soBloco.validadoPor).toBe('Time X')
    expect(soBloco.estado).toBe('parcial')
    const comFm = ok(minimo({ 'Regras de negócio': todas, Validação: '- Validado por: Time X' }, 'validado_por: "Time X"\n'))
    expect(comFm.estado).toBe('validado')
  })

  it('sem frontmatter, usa "Validado por/em" do bloco', () => {
    const d = ok(minimo({ Validação: 'Validado por: Time X\nValidado em: 2026-12-01' }))
    expect(d).toMatchObject({ validadoPor: 'Time X', validadoEm: '2026-12-01' })
  })

  it('estadoDerivado: inferido, parcial e validado (Obsoleta não conta; validado exige quem)', () => {
    const r = (...v: (string | null)[]) => v.map((validacao) => ({ validacao: validacao as ProdutoRegra['validacao'] }))
    expect(estadoDerivado([], null)).toBe('inferido')
    expect(estadoDerivado(r('Inferido', 'Obsoleta'), 'Time')).toBe('inferido')
    expect(estadoDerivado(r('Confirmado', 'Inferido'), 'Time')).toBe('parcial')
    expect(estadoDerivado(r('Confirmado', 'Corrigido', 'Obsoleta'), 'Time')).toBe('validado')
    expect(estadoDerivado(r('Confirmado', 'Corrigido'), null)).toBe('parcial')
    expect(estadoDerivado(r('Confirmado', null), 'Time')).toBe('parcial')
  })
})

describe('parseProduto: fora do contrato → fallback', () => {
  it('bloco faltando', () => {
    const r = parseProduto(minimo({ 'O que não faz': undefined }))
    expect(r).toEqual({ ok: false, reason: 'falta o bloco "## O que não faz"' })
  })

  it('bloco repetido', () => {
    const r = parseProduto(`${minimo()}\n## Quem usa\n- outro\n`)
    expect(r).toEqual({ ok: false, reason: 'bloco "## Quem usa" repetido' })
  })

  it('tabela de regras ou de dúvidas com cabeçalho diferente', () => {
    const r1 = parseProduto(minimo({ 'Regras de negócio': '| ID | Texto |\n|---|---|\n| R1 | x |' }))
    expect(r1.ok).toBe(false)
    if (!r1.ok) expect(r1.reason).toContain('tabela de regras')
    const r2 = parseProduto(minimo({ 'Dúvidas para produto': '| Pergunta | Origem |\n|---|---|\n| x | y |' }))
    expect(r2.ok).toBe(false)
    if (!r2.ok) expect(r2.reason).toContain('tabela de dúvidas')
  })

  it('markdown qualquer (sem os blocos) não quebra', () => {
    expect(parseProduto('# Só um título\n\ntexto').ok).toBe(false)
    expect(parseProduto('').ok).toBe(false)
  })
})

describe('parseProduto: leitura estrita como o produto_doc.py (CONTRATO §4)', () => {
  const R = '| ID | Regra | Evidência | Confiança | Validação |'
  const linha = '| R1 | a | `a.ts:1` | 🟡 | Confirmado |'
  const comRegras = (cab: string, sep = '|---|---|---|---|---|') => minimo({ 'Regras de negócio': `${cab}\n${sep}\n${linha}` })

  it.each([
    ['sem acento', '| ID | Regra | Evidencia | Confiança | Validação |'],
    ['em minúsculas', '| ID | Regra | Evidência | Confiança | validação |'],
    ['com coluna a mais', '| ID | Regra | Evidência | Confiança | Validação | Nota |'],
    ['com coluna a menos', '| ID | Regra | Evidência | Confiança |'],
    ['com sublinhado', '| _ID_ | Regra | Evidência | Confiança | Validação |'],
    ['em NFD', '| ID | Regra | Evide\u0302ncia | Confiança | Validação |'],
  ])('cabeçalho de regras %s → fallback', (_, cab) => {
    const r = parseProduto(comRegras(cab))
    expect(r.ok).toBe(false)
    if (!r.ok) expect(r.reason).toContain('tabela de regras')
  })

  it('cabeçalho com negrito e crase vale (o _clean_header tira * e `)', () => {
    expect(ok(comRegras('| **ID** | `Regra` | Evidência | **Confiança** | Validação |')).regras).toHaveLength(1)
  })

  it('separador com menos de 3 hífens não abre tabela: 0 regras e o texto fica no resto', () => {
    const d = ok(comRegras(R, '|:--|---|---|---|---|'))
    expect(d.regras).toEqual([])
    expect(d.regrasResto).toContain('| R1 |')
  })

  it('separador alinhado (:---:, ---:) abre tabela', () => {
    expect(ok(comRegras(R, '|:---|:---:|---:|---|---|')).regras).toHaveLength(1)
  })

  it(`separador com célula ruim depois da ${MAX_COLUNAS_TABELA}ª coluna não abre tabela`, () => {
    expect(ok(comRegras(R, `|${'---|'.repeat(MAX_COLUNAS_TABELA)} x |`)).regras).toEqual([])
    expect(ok(comRegras(R, `|${'---|'.repeat(MAX_COLUNAS_TABELA + 3)}`)).regras).toHaveLength(1)
  })

  it.each([
    ['**Confirmado**', null],
    ['confirmado', null],
    ['Confirmado\x1f', 'Confirmado'],
    [' Corrigido ', 'Corrigido'],
  ])('célula Validação %j → %s (valor exato depois do strip do python)', (cel, esperado) => {
    const d = ok(minimo({ 'Regras de negócio': regras([`| R1 | a | \`a.ts:1\` | 🟢 | ${cel} |`]) }))
    expect(d.regras[0].validacao).toBe(esperado)
  })

  it('bloco sem tabela tem 0 dúvidas e o texto fica no resto', () => {
    const d = ok(minimo({ 'Dúvidas para produto': 'Nenhuma por enquanto.' }))
    expect(d.duvidas).toEqual([])
    expect(d.duvidasResto).toBe('Nenhuma por enquanto.')
  })

  it('blocos fora da ordem do contrato → fallback', () => {
    const r = parseProduto(`${minimo({ 'O que é': undefined })}\n## O que é\nFaz x.\n`)
    expect(r).toEqual({ ok: false, reason: 'blocos fora da ordem do contrato' })
  })

  it('Divergências fora do lugar (depois de Validação) → fallback; no lugar vale', () => {
    const div = '| ID | Mudança | Situação |\n|---|---|---|\n| R1 | saiu | pendente |'
    const r = parseProduto(`${minimo()}\n## Divergências da reanálise\n${div}\n`)
    expect(r.ok).toBe(false)
    if (!r.ok) expect(r.reason).toContain('Divergências')
    expect(ok(minimo({ 'Divergências da reanálise': div })).divergenciasPendentes).toBe(1)
  })

  it('Divergências antes de Dúvidas → fallback (fora do lugar)', () => {
    const div = '| ID | Mudança | Situação |\n|---|---|---|\n| R1 | saiu | pendente |'
    const r = parseProduto(minimo().replace('## Dúvidas para produto', `## Divergências da reanálise\n${div}\n\n## Dúvidas para produto`))
    expect(r).toEqual({ ok: false, reason: '"## Divergências da reanálise" fora do lugar (entre Dúvidas e Validação)' })
  })

  it('Divergências repetida → fallback (bloco repetido)', () => {
    const div = '| ID | Mudança | Situação |\n|---|---|---|\n| R1 | saiu | pendente |'
    const r = parseProduto(
      minimo({ 'Divergências da reanálise': div }).replace('## Validação', `## Divergências da reanálise\n${div}\n\n## Validação`),
    )
    expect(r).toEqual({ ok: false, reason: 'bloco "## Divergências da reanálise" repetido' })
  })

  it(`tabela de divergências com mais de ${MAX_COLUNAS_TABELA} colunas → fallback (contagem não espelhada)`, () => {
    const n = MAX_COLUNAS_TABELA + 1
    const div = `|${' c |'.repeat(n)}\n|${'---|'.repeat(n)}\n|${' x |'.repeat(n - 1)} pendente |`
    expect(parseProduto(minimo({ 'Divergências da reanálise': div })).ok).toBe(false)
  })

  it('divergência com cabeçalho repetido: uma coluna só, com a última célula (dict do python)', () => {
    const div = '| ID | Situação | Situação |\n|---|---|---|\n| R1 | pendente | |\n| R2 | resolvido | pendente |'
    expect(ok(minimo({ 'Divergências da reanálise': div })).divergenciasPendentes).toBe(1)
  })

  it('título de bloco em NFD não é o do contrato → falta o bloco', () => {
    const r = parseProduto(minimo().replace('## Regras de negócio', '## Regras de nego\u0301cio'))
    expect(r).toEqual({ ok: false, reason: 'falta o bloco "## Regras de negócio"' })
  })

  it('BOM antes do "---": sem frontmatter (validado_por não fecha validado)', () => {
    const todas = regras(['| R1 | a | `a.ts:1` | 🟢 | Confirmado |'])
    const raw = minimo({ 'Regras de negócio': todas, Validação: 'Sem estado.' }, 'validado_por: "Time X"\n')
    expect(ok(raw).estado).toBe('validado')
    expect(ok(`\uFEFF${raw}`).estado).toBe('parcial')
  })

  it('"--- " com espaço abre e fecha o frontmatter (strip do python)', () => {
    const todas = regras(['| R1 | a | `a.ts:1` | 🟢 | Confirmado |'])
    const raw = minimo({ 'Regras de negócio': todas, Validação: 'Sem estado.' }, 'validado_por: "Time X"\n')
    const comEspaco = raw.replace('---\n', '--- \n').replace('\n---\n\n# x', '\n---  \n\n# x')
    expect(comEspaco).not.toBe(raw)
    expect(ok(comEspaco).estado).toBe('validado')
    expect(ok(comEspaco).titulo).toBe('x (produto)')
  })

  it.each([
    ['\u2028', 'U+2028'],
    ['\x85', 'NEL'],
    ['\v', 'VT'],
    ['\x1e', 'RS'],
    ['\u2029', 'U+2029'],
    ['\x1c', 'FS'],
    ['\x1d', 'GS'],
    ['\f', 'FF'],
  ])('%j (%s) quebra linha como o splitlines', (q) => {
    const d = ok(minimo({ Validação: `- Comentários: ok${q}- Estado: validado` }))
    expect(d.estado).toBe('validado')
  })

  it('"## " dentro de bloco de código não abre bloco; H2 fora do contrato vai para extras', () => {
    const d = ok(minimo({ 'O que é': 'Faz x.\n\n```md\n## Quem usa\n```' }) + '\n## Notas\nlivre\n')
    expect(d.blocos['O que é']).toContain('## Quem usa')
    expect(d.blocos['Quem usa']).toBe('- Cliente')
    expect(d.extras).toEqual([{ titulo: 'Notas', md: 'livre' }])
  })

  it('sem bloco de divergências → null e 0 pendentes', () => {
    const d = ok(minimo())
    expect(d.divergencias).toBeNull()
    expect(d.divergenciasPendentes).toBe(0)
  })

  it('linha curta na tabela não quebra (células faltantes vazias)', () => {
    const d = ok(minimo({ 'Regras de negócio': regras(['| R1 | só regra |']) }))
    expect(d.regras[0]).toMatchObject({ id: 'R1', regra: 'só regra', evidencia: '', confianca: null, validacao: null })
  })
})

describe('paridade com o produto_doc.py (mesmos .md nos dois parsers)', () => {
  const pasta = new URL('./fixtures/paridade/', import.meta.url)
  /**
   * Resumo (`summary`) e recusa de formato (`check`) do python para cada .md, gerados por
   * gerar_casos.mjs + gerar_esperado.py nesta pasta; não editados à mão.
   */
  type Esperado = { formato_ok: boolean } & Record<string, unknown>
  const { _origem, _datas, ...esperado } = JSON.parse(readFileSync(new URL('esperado.json', pasta), 'utf8')) as {
    _origem: string
    _datas: Record<string, boolean>
  } & Record<string, Esperado>
  const casosMd = readdirSync(pasta).filter((f) => f.endsWith('.md'))

  it('todo .md da pasta tem resumo do python, e vice-versa', () => {
    expect(_origem).toMatch(/produto_doc\.py sha256 [0-9a-f]{64}/)
    expect(casosMd.map((f) => f.slice(0, -3)).sort()).toEqual(Object.keys(esperado).sort())
  })

  it('datas.json e o veredito do python têm os mesmos valores, dos dois lados', () => {
    const datas = JSON.parse(readFileSync(new URL('datas.json', pasta), 'utf8')) as string[]
    expect(Object.keys(_datas)).toEqual(datas)
    expect(Object.values(_datas).filter(Boolean).length).toBeGreaterThan(5)
    expect(Object.values(_datas).filter((x) => !x).length).toBeGreaterThan(5)
  })

  // Veredito de `load_yaml("v: " + valor)` do python (FrontmatterInvalido = true), gerado por gerar_esperado.py.
  it.each(Object.entries(_datas))('dataImpossivelPy(%j) → %s (como o datetime do python)', (valor, impossivel) => {
    expect(dataImpossivelPy(valor)).toBe(impossivel)
  })

  it('a pasta tem casos dos dois lados (formato aceito e recusado)', () => {
    const lados = casosMd.map((f) => esperado[f.slice(0, -3)].formato_ok)
    expect(lados.filter(Boolean).length).toBeGreaterThan(10)
    expect(lados.filter((x) => !x).length).toBeGreaterThan(5)
  })

  it.each(casosMd)('%s: mesma recusa de formato, estado e contagens do python', (arquivo) => {
    const { formato_ok, ...resumo } = esperado[arquivo.slice(0, -3)]
    const r = parseProduto(readFileSync(new URL(arquivo, pasta), 'utf8'))
    expect(r.ok).toBe(formato_ok)
    if (!r.ok) return
    const d = r.doc
    const confirmadas = d.regras.filter((x) => x.validacao === 'Confirmado' || x.validacao === 'Corrigido').length
    expect({
      validacao: d.estado,
      regras: d.regras.length,
      confirmadas,
      duvidas: d.duvidas.length,
      divergencias: d.divergenciasPendentes,
    }).toEqual(resumo)
  })
})

describe('parseProduto: frontmatter como o yaml.safe_load / fm_str do python', () => {
  const todas = regras(['| R1 | a | `a.ts:1` | 🟢 | Confirmado |', '| R2 | b | `a.ts:2` | 🟢 | Corrigido |'])
  /** Todas as regras fechadas e sem "Estado:" digitado: o estado sai do validado_por do frontmatter. */
  const estadoCom = (fm: string) => ok(minimo({ 'Regras de negócio': todas, Validação: 'Sem estado.' }, fm)).estado

  it.each([
    ['lista', 'validado_por: [Time X]\n'],
    ['mapa', 'validado_por: {nome: Time X}\n'],
    ['só \\x1f (strip do python)', 'validado_por: "\\x1f"\n'],
  ])('validado_por em %s não fecha validado → parcial', (_, fm) => {
    expect(estadoCom(fm)).toBe('parcial')
  })

  it('validado_por escalar, inclusive número e entre \\x1f, fecha validado', () => {
    expect(estadoCom('validado_por: Time X\n')).toBe('validado')
    expect(estadoCom('validado_por: 0\n')).toBe('validado')
    expect(estadoCom('validado_por: "\\x1fTime X\\x1f"\n')).toBe('validado')
  })

  it('chave repetida vale a última (antes: DUPLICATE_KEY → frontmatter vazio → parcial)', () => {
    expect(estadoCom('validado_por: [Time X]\nvalidado_por: Time X\n')).toBe('validado')
    expect(estadoCom('validado_por: Time X\nvalidado_por: [Time X]\n')).toBe('parcial')
  })

  it('merge key "<<" mescla o mapa; chave escrita no mapa vence a mesclada', () => {
    expect(estadoCom('base: &b {validado_por: Time X}\n<<: *b\n')).toBe('validado')
    expect(estadoCom('base: &b {validado_por: Time X}\n<<: *b\nvalidado_por: [Time X]\n')).toBe('parcial')
  })

  it('validado_por em lista não aparece como "validado por": vale o do bloco', () => {
    const d = ok(minimo({ Validação: '- Validado por: Time Y' }, 'validado_por: [Time X]\n'))
    expect(d.validadoPor).toBe('Time Y')
  })

  // Os vereditos de dataImpossivelPy vêm do python: describe de paridade, `_datas` do esperado.json.
  it('data longa sem fim não trava a regex', () => {
    const t0 = performance.now()
    expect(dataImpossivelPy(`2024-01-01 10:00:00.${'1'.repeat(50_000)}x`)).toBe(false)
    expect(performance.now() - t0).toBeLessThan(2000)
  })

  it.each([
    ['data impossível', 'validado_em: 2024-13-45\n'],
    ['data impossível dentro de lista', 'datas: [2024-01-01, 2023-02-29]\n'],
    ['data impossível na chave', '2024-13-45: x\n'],
    ['YAML quebrado', 'validado_por: [Time X\n'],
  ])('frontmatter com %s → fallback (produto-frontmatter-invalido)', (_, fm) => {
    expect(parseProduto(minimo({}, fm))).toEqual({ ok: false, reason: 'frontmatter YAML inválido' })
  })

  it('data impossível entre aspas é texto (lá também) e a aba abre', () => {
    expect(ok(minimo({}, 'validado_em: "2024-13-45"\n')).validadoEm).toBe('2024-13-45')
  })

  const recusado = { ok: false, reason: 'frontmatter YAML inválido' }

  // CONTRATO §2 adendo 19h55 (correção 20h35): tabela "deve aceitar / deve rejeitar"; os mesmos
  // casos estão nas fixtures p76–p130 com o veredito do python.
  it.each([
    ['validado_em: 2025-01-31\n'],
    ['validado_em: "2025-01-31"\n'],
    ['validado_em: 0o17\n'],
    ['validado_em: 1_000\n'],
    ['titulo: "Oi!"\n'],
    ['titulo: a!b\n'],
    ['titulo: "!importante"\n'],
    ['# !x\n'],
    ['chave: x # !y\n'],
    ["a: 'x' # !y\n"],
    ['nota: "a: !b"\n'],
    ['nota: >\n  !x\n'],
    ['a: 1\nb: [x, 2024-01-01]\nc: {d: e}\n<<: {f: g}\nh: &k v\ni: *k\nj: ~\nk: yes\nl: 0o17\n? m\n: n\no: |\n  x\n'],
  ])('sem tag explícita, a aba abre: %j', (fm) => {
    expect(parseProduto(minimo({}, fm)).ok).toBe(true)
  })

  it.each([
    ['validado_em: !!int abc\n'],
    ['validado_em: !!float x\n'],
    ['validado_em: !!bool maybe\n'],
    ['validado_em: !!timestamp abc\n'],
    ['validado_em: !!timestamp 2024-13-45\n'],
    ['validado_em: !!null x\n'],
    ['validado_em: !!binary @@@\n'],
    ['validado_em: !!int 0x1G\n'],
    ['validado_em: !!str 2024-13-45\n'],
    ['validado_em: !!int 12\n'],
    ['validado_em: !!map {}\n'],
    ['validado_em: !!seq abc\n'],
    ['validado_em: !!set {a}\n'],
    ['validado_em: !!omap [a]\n'],
    ['validado_em: !!python/name:os.system\n'],
    ['validado_em: !foo 2024-01-01\n'],
    ['validado_em: 2024-13-45T10:00:00\n'],
    ['sources:\n  - !x\n'],
    ['extra: {a: !!str b}\n'],
    ['extra: [!x]\n'],
    ['extra: [a,!x]\n'],
    ['!!str chave: v\n'],
    ['validado_em: ! 2024-01-01\n'],
    // Furos da regex por linha (q19–q26): a regra estrutural pega.
    ['a: &x !!null x\n'],
    ['a: &x !!timestamp 2024-13-45\n'],
    ['a: &x !!omap [a]\n'],
    ['? !!str k\n: v\n'],
    [`a:\n${' '.repeat(12)}!!null x\n`],
    [`a:${' '.repeat(11)}!!null x\n`],
    ['a: [x, &y !!null z]\n'],
    ['a: !<tag:x,2000:y> v\n'],
  ])('tag explícita (ou data impossível) → fallback: %j', (fm) => {
    expect(parseProduto(minimo({}, fm))).toEqual(recusado)
  })

  it('frontmatter com muitos nós no teto do arquivo não trava a procura de tag', () => {
    const t0 = performance.now()
    expect(parseProduto(minimo({}, `nota: [${'a, '.repeat(90_000)}b]\n`)).ok).toBe(true)
    expect(parseProduto(minimo({}, `nota: [${'a, '.repeat(90_000)}!x]\n`))).toEqual(recusado)
    expect(performance.now() - t0).toBeLessThan(5000)
  })

  // CONTRATO §2 adendo 21h40: teto de níveis de coleção; `n` conta a raiz do frontmatter. Os
  // mesmos casos estão nas fixtures p131–p141 com o veredito do python.
  const listaFluxo = (n: number, tag = '') => `a: ${'['.repeat(n - 2)}${tag}[x${']'.repeat(n - 1)}\n`
  const listaBloco = (n: number) => `a:\n  ${'- '.repeat(n - 1)}x\n`
  const mapaBloco = (n: number) =>
    Array.from({ length: n }, (_, i) => `${'  '.repeat(i)}b:${i === n - 1 ? ' x' : ''}\n`).join('')
  const N = MAX_NIVEIS_FRONTMATTER

  it('o teto é 100 níveis (CONTRATO §2 21h40)', () => {
    expect(MAX_NIVEIS_FRONTMATTER).toBe(100)
  })

  it.each([
    ['lista em fluxo', listaFluxo],
    ['lista em bloco', listaBloco],
    ['mapa em bloco', mapaBloco],
  ])('aninhamento de %s: no teto abre, um acima cai no fallback', (_, gera) => {
    expect(parseProduto(minimo({}, gera(N))).ok).toBe(true)
    expect(parseProduto(minimo({}, gera(N + 1)))).toEqual(recusado)
  })

  it('produto real (3 níveis: sources lista de mapas) abre', () => {
    expect(parseProduto(minimo({}, 'sources:\n  - path: a.ts\n    linha: 1\n')).ok).toBe(true)
  })

  it('tag no 100º nível e tag no 101º: os dois caem no fallback', () => {
    expect(parseProduto(minimo({}, listaFluxo(N, '!!seq ')))).toEqual(recusado)
    expect(parseProduto(minimo({}, listaFluxo(N + 1, '!!seq ')))).toEqual(recusado)
  })

  it('alias não abre nível: alias de lista funda no teto, dentro de outra lista, abre', () => {
    const fm = `l: &l ${listaFluxo(N).slice(3, -1)}\nm: [*l]\n`
    expect(parseProduto(minimo({}, fm)).ok).toBe(true)
  })

  it('20 000 níveis em ~40 KB (fluxo e bloco) caem no fallback em menos de 1 s', () => {
    const t0 = performance.now()
    expect(parseProduto(minimo({}, listaFluxo(20_000)))).toEqual(recusado)
    expect(parseProduto(minimo({}, listaBloco(20_000)))).toEqual(recusado)
    expect(performance.now() - t0).toBeLessThan(1000)
  })

  it('documento largo e raso (10 000 chaves no nível 1) abre', () => {
    const fm = Array.from({ length: 10_000 }, (_, i) => `k${i}: ${i}\n`).join('')
    expect(fm.length).toBeLessThan(MAX_PRODUTO_CHARS)
    expect(parseProduto(minimo({}, fm)).ok).toBe(true)
  })

  it.each([
    ['âncora repetida (ComposerError lá)', 'a: &x 1\nb: &x 2\n'],
    ['chave lista em bloco', '? [a, b]\n: x\n'],
    ['chave lista em fluxo', '[a, b]: x\n'],
    ['chave mapa em fluxo', '{a: 1}: x\n'],
    ['chave alias de lista', 'l: &l [a]\n? *l\n: x\n'],
    ['\\x1f cru na chave (NON_PRINTABLE)', 'a\x1fb: x\n'],
    ['\\x7f cru', 'nota: a\x7fb\n'],
    ['\\x07 cru entre aspas', 'nota: "a\x07b"\n'],
    ['merge de número', '<<: 5\n'],
    ['merge de lista de número', '<<: [5]\n'],
    ['merge de alias de lista', 'l: &l [a]\n<<: *l\n'],
  ])('%s → fallback', (_, fm) => {
    expect(parseProduto(minimo({}, fm))).toEqual(recusado)
  })

  it.each([
    ['âncora e alias', 'a: &x 1\nb: *x\n'],
    ['chave alias de escalar', 's: &s k\n? *s\n: x\n'],
    ['\\xa0 cru (imprimível lá)', 'nota: a\xa0b\n'],
    ['escape \\x1f entre aspas (o texto não tem o caractere)', 'nota: "a\\x1fb"\n'],
  ])('%s: a aba abre', (_, fm) => {
    expect(parseProduto(minimo({}, fm)).ok).toBe(true)
  })
})

describe('parseProduto: linha "Estado:" como o ESTADO_LINE do python', () => {
  it('"Estado: `validado`" com crase vale validado (strip de "*_ `" antes da palavra)', () => {
    const d = ok(minimo({ Validação: '- Estado: `validado`' }))
    expect(d.validacao.estado).toBe('validado')
    expect(d.estado).toBe('validado')
  })

  it('espaço ideográfico (U+3000) conta como espaço do \\s do python', () => {
    expect(ok(minimo({ Validação: '-\u3000Estado:\u3000validado' })).estado).toBe('validado')
  })

  it.each(['> Estado: validado', '-Estado: validado', '_Estado:_ validado', '**Estado**: validado', 'ESTADO: Validado'])(
    '%s → validado e fora do resto',
    (linha) => {
      const d = ok(minimo({ Validação: `${linha}\nComo confirmar: ver a tabela.` }))
      expect(d.validacao.estado).toBe('validado')
      expect(d.estado).toBe('validado')
      expect(d.validacao.resto).toBe('Como confirmar: ver a tabela.')
    },
  )

  it('validado_por só com espaços não fecha validado (fm_str faz strip)', () => {
    const todas = regras(['| R1 | Quando a, b. | `a.ts:1` | 🟢 | Confirmado |'])
    const d = ok(minimo({ 'Regras de negócio': todas, Validação: '- Validado por: Time X' }, 'validado_por: "   "\n'))
    expect(d.estado).toBe('parcial')
    expect(d.validadoPor).toBe('Time X')
  })
})

describe('parseProduto: títulos e linhas como o produto_doc.py', () => {
  it('"##Regras de negócio" sem espaço não abre bloco → falta o bloco', () => {
    const r = parseProduto(minimo().replace('## Regras de negócio', '##Regras de negócio'))
    expect(r).toEqual({ ok: false, reason: 'falta o bloco "## Regras de negócio"' })
  })

  it('H1 dentro de um bloco fica no conteúdo e não troca o título', () => {
    const d = ok(minimo({ 'O que é': 'Faz x.\n# Outro título' }))
    expect(d.titulo).toBe('x (produto)')
    expect(d.blocos['O que é']).toBe('Faz x.\n# Outro título')
  })

  it.each([
    ['## x', '##', 'x'],
    ['##\u3000x', '##', 'x'],
    ['##\x1fx', '##', 'x'],
    ['##\tx ##', '##', 'x'],
    ['### x', '##', null],
    ['##x', '##', null],
    ['## ', '##', null],
    ['# x', '#', 'x'],
    ['## x', '#', null],
  ])('tituloDe(%j, %j) → %j (isspace e strip do python)', (linha, marcador, esperado) => {
    expect(tituloDe(linha, marcador as '#' | '##')).toBe(esperado)
  })

  it('"### Quem usa" não é o bloco "## Quem usa" → falta o bloco', () => {
    const r = parseProduto(minimo().replace('## Quem usa', '### Quem usa'))
    expect(r).toEqual({ ok: false, reason: 'falta o bloco "## Quem usa"' })
  })

  it('H2 indentado não abre bloco; "## X ##" perde o fechamento', () => {
    const d = ok(minimo({ 'O que é': 'Faz x.\n  ## Notas' }).replace('## Quem usa', '## Quem usa ##'))
    expect(d.blocos['O que é']).toContain('## Notas')
    expect(d.blocos['Quem usa']).toBe('- Cliente')
    expect(d.extras).toEqual([])
  })

  it('cerca de código indentada também esconde H2; "\\r" sozinho quebra linha', () => {
    const d = ok(minimo({ 'O que é': 'Faz x.\n    ```\n## Quem usa\n    ```' }))
    expect(d.blocos['O que é']).toContain('## Quem usa')
    expect(ok(minimo().replace(/\n/g, '\r')).regras).toHaveLength(1)
  })

  it('divergência pendente olha só a última célula não vazia', () => {
    const div = '| ID | Mudança | Situação |\n|---|---|---|\n| R1 | pendente | resolvido |\n| R2 | saiu | **Pendente** |\n| R3 | x | resolvido |'
    const d = ok(minimo({ 'Divergências da reanálise': div }))
    expect(d.divergenciasPendentes).toBe(1)
  })
})

describe('linha longa não trava (regex sem retrocesso)', () => {
  // 3 cópias da linha ficam abaixo de MAX_PRODUTO_CHARS (senão o fallback nem parseia).
  const n = 50_000
  const espacos = ' '.repeat(n)
  it.each([
    ['título H2', `## a${espacos}x`],
    ['título H1', `# a${espacos}x`],
    ['linha Estado', `- Estado: a${espacos}x`],
    ['linha Validado por', `- Validado por: a${espacos}x`],
    ['separador de tabela', `| ID | Regra |\n|-${espacos}x`],
    ['espaços antes do rótulo', `${espacos}x`],
  ])('%s com 50 mil espaços em menos de 2 s', (_, linha) => {
    // Com retrocesso, 50 mil espaços levam dezenas de segundos; 2 s dá folga para máquina lenta.
    // Antes do título (H1 ainda não lido), antes da tabela de dúvidas (procura de tabela) e no bloco Validação.
    const duvidas = `${linha}\n\n| ID | Pergunta | Por que importa | Origem |\n|---|---|---|---|\n| D1 | P? | Q | O |`
    const raw = minimo({ 'Dúvidas para produto': duvidas, Validação: `- Estado: inferido\n${linha}` }).replace(
      '\n# x (produto)',
      `\n${linha}\n# x (produto)`,
    )
    expect(raw.length).toBeLessThan(MAX_PRODUTO_CHARS)
    const t0 = performance.now()
    parseProduto(raw)
    expect(performance.now() - t0).toBeLessThan(2000)
  })
})

describe('splitRow', () => {
  it('separa células e aceita \\| dentro da célula', () => {
    expect(splitRow('| a | b \\| c | d |')).toEqual(['a', 'b | c', 'd'])
    expect(splitRow('a | b')).toEqual(['a', 'b'])
  })
})

describe('tetos de entrada', () => {
  it(`arquivo acima de ${MAX_PRODUTO_CHARS} caracteres cai no fallback sem parsear`, () => {
    const r = parseProduto(minimo({ 'O que é': 'x'.repeat(MAX_PRODUTO_CHARS) }))
    expect(r.ok).toBe(false)
    if (!r.ok) expect(r.reason).toContain(String(MAX_PRODUTO_CHARS))
  })

  it('no teto exato (em code points) vale; 1 caractere a mais cai no fallback', () => {
    // O mínimo tem 🟢 (2 unidades UTF-16, 1 code point): a conta é em code points, como o len do python.
    const livre = MAX_PRODUTO_CHARS - [...minimo({ 'O que é': '' })].length
    const noTeto = minimo({ 'O que é': 'x'.repeat(livre) })
    expect([...noTeto].length).toBe(MAX_PRODUTO_CHARS)
    expect(parseProduto(noTeto).ok).toBe(true)
    expect(parseProduto(minimo({ 'O que é': 'x'.repeat(livre + 1) })).ok).toBe(false)
  })

  it(`acima de 2× o teto nem converte: volta sem copiar o texto`, () => {
    const enorme = 'x'.repeat(2 * MAX_PRODUTO_CHARS + 1)
    const t0 = performance.now()
    const r = parseProduto(enorme)
    // Folga larga para máquina lenta: a cópia + conversão + contagem levaria bem mais.
    expect(performance.now() - t0).toBeLessThan(250)
    expect(r.ok).toBe(false)
    if (!r.ok) expect(r.reason).toContain(String(MAX_PRODUTO_CHARS))
  })

  it('quase 2× o teto em unidades UTF-16 (emoji) e no teto exato em code points: vale (corte de 2× não é apertado demais)', () => {
    const k = MAX_PRODUTO_CHARS - [...minimo({ 'O que é': '' })].length
    const raw = minimo({ 'O que é': '😀'.repeat(k) })
    expect([...raw].length).toBe(MAX_PRODUTO_CHARS)
    expect(raw.length).toBeGreaterThan(1.9 * MAX_PRODUTO_CHARS)
    expect(parseProduto(raw).ok).toBe(true)
    expect(parseProduto(minimo({ 'O que é': '😀'.repeat(k + 1) })).ok).toBe(false)
  })

  it('teto em code points (len do python): emoji conta 1, não 2', () => {
    const k = MAX_PRODUTO_CHARS / 2 + 1000
    const raw = minimo({ 'O que é': '😀'.repeat(k) })
    expect(raw.length).toBeGreaterThan(MAX_PRODUTO_CHARS)
    expect(parseProduto(raw).ok).toBe(true)
    expect(parseProduto(minimo({ 'O que é': '😀'.repeat(MAX_PRODUTO_CHARS) })).ok).toBe(false)
  })

  it('teto depois de "\\r\\n" → "\\n" (como o python): CRLF não conta em dobro', () => {
    const base = minimo({ 'O que é': 'a\n'.repeat(MAX_PRODUTO_CHARS / 2 - 1000) })
    expect(base.length).toBeLessThan(MAX_PRODUTO_CHARS)
    const crlf = base.replace(/\n/g, '\r\n')
    expect(crlf.length).toBeGreaterThan(MAX_PRODUTO_CHARS)
    expect(parseProduto(crlf).ok).toBe(true)
  })

  it(`tabela corta em ${MAX_LINHAS_TABELA} linhas e informa quantas ficaram de fora`, () => {
    const linhas = Array.from({ length: MAX_LINHAS_TABELA + 7 }, (_, i) => `| R${i} | a | b | 🟢 | Inferido |`)
    const d = ok(minimo({ 'Regras de negócio': regras(linhas) }))
    expect(d.regras).toHaveLength(MAX_LINHAS_TABELA)
    expect(d.cortadas.regras).toBe(7)
  })

  it(`linha com mais de ${MAX_COLUNAS_TABELA} colunas é cortada`, () => {
    const cells = splitRow(`|${Array.from({ length: MAX_COLUNAS_TABELA + 5 }, (_, i) => ` c${i} `).join('|')}|`)
    expect(cells).toHaveLength(MAX_COLUNAS_TABELA)
    expect(cells[0]).toBe('c0')
  })
})
