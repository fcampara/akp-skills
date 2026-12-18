import { describe, expect, it } from 'vitest'
import {
  defaultViewState,
  parseViewState,
  selectionNeedsCompleta,
  serializeViewState,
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
