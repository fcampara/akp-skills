import { readdirSync, readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'
import {
  BLOCOS_PRODUTO,
  estadoDerivado,
  MAX_COLUNAS_TABELA,
  MAX_LINHAS_TABELA,
  MAX_PRODUTO_CHARS,
  parseProduto,
  splitRow,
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
  const esperado = JSON.parse(readFileSync(new URL('esperado.json', pasta), 'utf8')) as Record<string, Esperado>
  const casosMd = readdirSync(pasta).filter((f) => f.endsWith('.md'))

  it('todo .md da pasta tem resumo do python, e vice-versa', () => {
    expect(casosMd.map((f) => f.slice(0, -3)).sort()).toEqual(Object.keys(esperado).filter((k) => k !== '_origem').sort())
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

describe('mutantes do Reviewer (E3.1)', () => {
  const todas = regras(['| R1 | a | `a.ts:1` | 🟢 | Confirmado |', '| R2 | b | `a.ts:2` | 🟢 | Corrigido |'])

  it('T3: "Estado: `validado`" com crase vale validado (strip de "*_ `" antes da palavra)', () => {
    const d = ok(minimo({ Validação: '- Estado: `validado`' }))
    expect(d.validacao.estado).toBe('validado')
    expect(d.estado).toBe('validado')
  })

  it('T5: "##Regras de negócio" sem espaço não abre bloco → falta o bloco', () => {
    const r = parseProduto(minimo().replace('## Regras de negócio', '##Regras de negócio'))
    expect(r).toEqual({ ok: false, reason: 'falta o bloco "## Regras de negócio"' })
  })

  it.each([
    ['lista', 'validado_por: [Time X]\n'],
    ['mapa', 'validado_por: {nome: Time X}\n'],
  ])('T13: validado_por em %s não fecha validado → parcial', (_, fm) => {
    const d = ok(minimo({ 'Regras de negócio': todas, Validação: 'Sem estado.' }, fm))
    expect(d.estado).toBe('parcial')
  })

  it('T13 (controle): validado_por escalar, inclusive número, fecha validado', () => {
    expect(ok(minimo({ 'Regras de negócio': todas, Validação: 'Sem estado.' }, 'validado_por: Time X\n')).estado).toBe('validado')
    expect(ok(minimo({ 'Regras de negócio': todas, Validação: 'Sem estado.' }, 'validado_por: 0\n')).estado).toBe('validado')
  })

  it('T20: H1 dentro de um bloco fica no conteúdo e não troca o título', () => {
    const d = ok(minimo({ 'O que é': 'Faz x.\n# Outro título' }))
    expect(d.titulo).toBe('x (produto)')
    expect(d.blocos['O que é']).toBe('Faz x.\n# Outro título')
  })
})

describe('parseProduto: linha "Estado:" como o ESTADO_LINE do python', () => {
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
  ])('%s com 50 mil espaços em menos de 1 s', (_, linha) => {
    // Antes do título (H1 ainda não lido), antes da tabela de dúvidas (procura de tabela) e no bloco Validação.
    const duvidas = `${linha}\n\n| ID | Pergunta | Por que importa | Origem |\n|---|---|---|---|\n| D1 | P? | Q | O |`
    const raw = minimo({ 'Dúvidas para produto': duvidas, Validação: `- Estado: inferido\n${linha}` }).replace(
      '\n# x (produto)',
      `\n${linha}\n# x (produto)`,
    )
    expect(raw.length).toBeLessThan(MAX_PRODUTO_CHARS)
    const t0 = performance.now()
    parseProduto(raw)
    expect(performance.now() - t0).toBeLessThan(1000)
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

  it(`acima de 4× o teto nem converte: volta na hora, sem copiar o texto`, () => {
    const enorme = 'x'.repeat(4 * MAX_PRODUTO_CHARS + 1)
    const t0 = performance.now()
    const r = parseProduto(enorme)
    expect(performance.now() - t0).toBeLessThan(50)
    expect(r.ok).toBe(false)
    if (!r.ok) expect(r.reason).toContain(String(MAX_PRODUTO_CHARS))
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
