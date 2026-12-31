import { describe, expect, it } from 'vitest'
import {
  abaFor,
  abaGravada,
  defaultViewState,
  parseViewState,
  selecionarNo,
  selectionNeedsCompleta,
  serializeViewState,
  trocarVisao,
  type ViewState,
} from './urlState'

const D = {
  types: new Set(['service', 'topic', 'api']),
  validTypes: new Set(['api', 'database', 'service', 'topic']),
}

describe('urlState', () => {
  it('estado padrão vira query vazia e volta igual', () => {
    const s = defaultViewState(D)
    expect(serializeViewState(s, D)).toBe('')
    expect(parseViewState('', D)).toEqual(s)
  })

  it('Focus vira ?focus=<id> e a seleção igual ao Focus é omitida', () => {
    const s: ViewState = { ...defaultViewState(D), focus: 'svc:a', sel: 'svc:a' }
    expect(serializeViewState(s, D)).toBe('?focus=svc%3Aa')
    expect(parseViewState('?focus=svc%3Aa', D)).toEqual(s)
  })

  it('ida e volta com todos os campos', () => {
    const s: ViewState = {
      ...defaultViewState(D),
      focus: 'db:x',
      sel: 'topic:y',
      types: new Set(['database', 'service']),
      gcp: 'proj-1',
      flow: false,
      runtime: false,
      hl: 'consul kv',
    }
    const q = serializeViewState(s, D)
    expect(q).toBe('?focus=db%3Ax&sel=topic%3Ay&types=database%2Cservice&gcp=proj-1&flow=0&runtime=0&hl=consul+kv')
    expect(parseViewState(q, D)).toEqual(s)
  })

  it('só seleção, sem Focus', () => {
    const s = parseViewState('?sel=external_system:consul-kv', D)
    expect(s.focus).toBeNull()
    expect(s.sel).toBe('external_system:consul-kv')
    expect(serializeViewState(s, D)).toBe('?sel=external_system%3Aconsul-kv')
  })

  it('ignora tipos inválidos e cai no padrão se nada sobra', () => {
    expect([...parseViewState('?types=service,bogus', D).types]).toEqual(['service'])
    expect(parseViewState('?types=bogus', D).types).toEqual(D.types)
    expect(parseViewState('?types=', D).types).toEqual(D.types)
  })

  it('flags aceitam 0/1/true/false; resto é padrão', () => {
    expect(parseViewState('?flow=false&runtime=1', D)).toMatchObject({ flow: false, runtime: true })
    expect(parseViewState('?flow=talvez', D).flow).toBe(true)
  })

  it('leitura, pesquisa e Saúde vão e voltam pela URL', () => {
    const s: ViewState = {
      ...defaultViewState(D),
      doc: 'docs/a/b.md',
      sec: 'integracoes',
      q: 'consul',
      tipo: 'service',
      dominio: 'payments',
      view: 'saude',
    }
    const q = serializeViewState(s, D)
    expect(q).toBe('?doc=docs%2Fa%2Fb.md&sec=integracoes&q=consul&tipo=service&dominio=payments&view=saude')
    expect(parseViewState(q, D)).toEqual(s)
    expect(parseViewState('?sec=x&view=outra', D)).toMatchObject({ sec: null, view: 'grafo' })
  })

  it('visão Produto: ?view=produto (lista) e &dominio=<id> (domínio) vão e voltam', () => {
    const lista: ViewState = { ...defaultViewState(D), view: 'produto' }
    expect(serializeViewState(lista, D)).toBe('?view=produto')
    expect(parseViewState('?view=produto', D)).toEqual(lista)
    const dominio: ViewState = { ...lista, dominio: 'loja' }
    const q = serializeViewState(dominio, D)
    expect(q).toBe('?dominio=loja&view=produto')
    expect(parseViewState(q, D)).toEqual(dominio)
    // A mesma chave `dominio` é o filtro da busca: fora da visão Produto continua valendo só para ela.
    expect(parseViewState('?dominio=loja', D)).toMatchObject({ view: 'grafo', dominio: 'loja' })
    expect(parseViewState('?view=Produto', D).view).toBe('grafo')
    expect(parseViewState('?view=produto&dominio=%20', D)).toMatchObject({ view: 'produto', dominio: null })
  })

  it('padrão de flow configurável: ?flow=1 liga quando o padrão é desligado', () => {
    const D2 = { ...D, flow: false }
    expect(defaultViewState(D2).flow).toBe(false)
    expect(serializeViewState({ ...defaultViewState(D2), flow: true }, D2)).toBe('?flow=1')
    expect(parseViewState('?flow=1', D2).flow).toBe(true)
    expect(parseViewState('', D2).flow).toBe(false)
  })

  it('visão por camada é o padrão; modo, plataforma e lib vão e voltam mantendo sel e hl', () => {
    expect(defaultViewState(D)).toMatchObject({ modo: 'camadas', plat: false, lib: null })
    const s: ViewState = { ...defaultViewState(D), modo: 'dominios', plat: true, lib: 'lib:ui-kit', sel: 'svc:a', hl: 'loja' }
    const q = serializeViewState(s, D)
    expect(q).toBe('?sel=svc%3Aa&hl=loja&modo=dominios&plat=1&lib=lib%3Aui-kit')
    expect(parseViewState(q, D)).toEqual(s)
    expect(serializeViewState({ ...defaultViewState(D), modo: 'completa' }, D)).toBe('?modo=completa')
    expect(parseViewState('?modo=outro&plat=x', D)).toMatchObject({ modo: 'camadas', plat: false })
  })
})

describe('aba da ficha (aba=produto|tecnico)', () => {
  it('padrão null fica fora da URL; escolha explícita vai e volta junto com sel', () => {
    expect(defaultViewState(D).aba).toBeNull()
    for (const aba of ['produto', 'tecnico'] as const) {
      const s: ViewState = { ...defaultViewState(D), sel: 'svc:a', aba }
      const q = serializeViewState(s, D)
      expect(q).toBe(`?sel=svc%3Aa&aba=${aba}`)
      expect(parseViewState(q, D)).toEqual(s)
    }
  })

  it('combina com doc e sec (leitura aberta por cima da ficha)', () => {
    const s: ViewState = { ...defaultViewState(D), sel: 'svc:a', aba: 'produto', doc: 'docs/produto/a.md', sec: 'regras' }
    expect(parseViewState(serializeViewState(s, D), D)).toEqual(s)
  })

  it('sem sel a aba não significa nada: some na leitura e na escrita', () => {
    expect(parseViewState('?aba=produto', D).aba).toBeNull()
    expect(serializeViewState({ ...defaultViewState(D), aba: 'tecnico' }, D)).toBe('')
  })

  it('valor inválido vira null', () => {
    expect(parseViewState('?sel=svc%3Aa&aba=outra', D).aba).toBeNull()
    expect(parseViewState('?sel=svc%3Aa&aba=', D).aba).toBeNull()
  })

  it('abaFor: Produto quando o nó tem e a pessoa não escolheu Técnico', () => {
    expect(abaFor(null, true)).toBe('produto')
    expect(abaFor('produto', true)).toBe('produto')
    expect(abaFor('tecnico', true)).toBe('tecnico')
    expect(abaFor(null, false)).toBe('tecnico')
    expect(abaFor('produto', false)).toBe('tecnico')
  })

  it('abaGravada: a aba padrão do nó vira null (não vai à URL); a outra fica', () => {
    expect(abaGravada('produto', true)).toBeNull()
    expect(abaGravada('tecnico', true)).toBe('tecnico')
    expect(abaGravada('tecnico', false)).toBeNull()
  })
})

describe('trocarVisao e selecionarNo (Produto ↔ Grafo/Saúde, domínio e ficha na URL)', () => {
  it('trocarVisao: sair do Produto solta o domínio (filtro da busca); Grafo↔Saúde mantém o filtro', () => {
    expect(trocarVisao({ view: 'produto', dominio: 'loja' }, 'grafo')).toEqual({ view: 'grafo', dominio: null })
    expect(trocarVisao({ view: 'produto', dominio: 'loja' }, 'saude')).toEqual({ view: 'saude', dominio: null })
    expect(trocarVisao({ view: 'grafo', dominio: 'loja' }, 'saude')).toEqual({ view: 'saude', dominio: 'loja' })
    expect(trocarVisao({ view: 'saude', dominio: 'loja' }, 'grafo')).toEqual({ view: 'grafo', dominio: 'loja' })
    expect(trocarVisao({ view: 'grafo', dominio: 'loja' }, 'produto')).toEqual({ view: 'produto', dominio: null })
    // Volta com serialize: a URL da ficha aberta pelo Produto não carrega `dominio`.
    const ficha = { ...defaultViewState(D), ...trocarVisao({ view: 'produto', dominio: 'loja' }, 'grafo'), sel: 'svc:a' }
    expect(serializeViewState(ficha, D)).not.toContain('dominio')
  })

  it('selecionarNo: Produto → busca → Grafo solta o domínio e abre a ficha; no Grafo o filtro fica', () => {
    const ctx = { validTypes: D.validTypes, dentroDoFoco: false, viewIds: new Set(['svc:a']) }
    const produto: ViewState = { ...defaultViewState(D), view: 'produto', dominio: 'loja', q: 'pag', aba: 'tecnico' }
    const s = selecionarNo(produto, { id: 'svc:a', type: 'service' }, ctx, { doc: null, sec: null })
    expect(s).toMatchObject({ view: 'grafo', dominio: null, sel: 'svc:a', q: 'pag', aba: null, modo: 'camadas' })
    expect(serializeViewState(s, D)).toBe('?sel=svc%3Aa&q=pag')
    // Já no Grafo, `dominio` é o filtro da busca e continua.
    const grafo: ViewState = { ...defaultViewState(D), dominio: 'loja', q: 'pag' }
    expect(selecionarNo(grafo, { id: 'svc:a', type: 'service' }, ctx)).toMatchObject({ view: 'grafo', dominio: 'loja' })
  })

  it('selecionarNo: liga o tipo do nó, sai do Focus que não o contém e vai à completa fora do view.json', () => {
    const ctx = { validTypes: D.validTypes, dentroDoFoco: false, viewIds: new Set(['svc:a']) }
    const base: ViewState = { ...defaultViewState(D), focus: 'svc:b' }
    const s = selecionarNo(base, { id: 'db:x', type: 'database' }, ctx)
    expect([...s.types].sort()).toEqual(['api', 'database', 'service', 'topic'])
    expect(s).toMatchObject({ focus: null, sel: 'db:x', modo: 'completa' })
    // No Focus que contém o nó: Focus e modo ficam.
    expect(selecionarNo(base, { id: 'db:x', type: 'database' }, { ...ctx, dentroDoFoco: true })).toMatchObject({
      focus: 'svc:b',
      modo: 'camadas',
    })
    // Tipo fora dos válidos não entra no filtro de tipos.
    expect(selecionarNo(base, { id: 'lib:x', type: 'lib' }, ctx).types).toBe(base.types)
  })
})

describe('selectionNeedsCompleta', () => {
  const ids = new Set(['svc:a'])
  const s = (o: Partial<Pick<ViewState, 'sel' | 'focus' | 'modo'>>) => ({
    sel: null,
    focus: null,
    modo: 'camadas' as const,
    ...o,
  })
  it('sel fora do view.json na visão por camada/domínio vai para a completa', () => {
    expect(selectionNeedsCompleta(s({ sel: 'lib:x' }), ids)).toBe(true)
    expect(selectionNeedsCompleta(s({ sel: 'lib:x', modo: 'dominios' }), ids)).toBe(true)
    // Sem view.json válido (conjunto vazio): só a completa desenha.
    expect(selectionNeedsCompleta(s({ sel: 'svc:a' }), new Set())).toBe(true)
  })
  it('fica onde está: nó do view.json, sem seleção, já na completa, em Focus ou view.json carregando', () => {
    expect(selectionNeedsCompleta(s({ sel: 'svc:a' }), ids)).toBe(false)
    expect(selectionNeedsCompleta(s({}), ids)).toBe(false)
    expect(selectionNeedsCompleta(s({ sel: 'lib:x', modo: 'completa' }), ids)).toBe(false)
    expect(selectionNeedsCompleta(s({ sel: 'lib:x', focus: 'svc:a' }), ids)).toBe(false)
    expect(selectionNeedsCompleta(s({ sel: 'lib:x' }), null)).toBe(false)
  })
})
