// Gera os .md de paridade python × viewer (E3 e E3.1: leitura estrita do produto_doc.py).
// Uso (na raiz do akp-skills): node packages/viewer/src/data/fixtures/paridade/gerar_casos.mjs packages/viewer/src/data/fixtures/paridade
// Depois: gerar_esperado.py (resumo e recusa de formato pelo python). Valores fictícios.
import { mkdirSync, writeFileSync } from 'node:fs'
import { join } from 'node:path'

const dest = process.argv[2]
if (!dest) throw new Error('pasta-destino')
mkdirSync(dest, { recursive: true })

const R = '| ID | Regra | Evidência | Confiança | Validação |\n|---|---|---|---|---|\n'
const linhas = (v) => v.map((x, i) => `| R${i + 1} | Quando a, b. | \`a.ts:${i + 1}\` | 🟢 | ${x} |`).join('\n')
const reg = (...v) => R + linhas(v)
const D = '| ID | Pergunta | Por que importa | Origem |\n|---|---|---|---|\n| D1 | P? | Q | O |'

/** extra: 'fechamento' (`## Validação ##`) ou 'div-depois' (Divergências depois de Validação). */
const doc = (over = {}, fm = '', extra = '') => {
  const corpo = {
    'O que é': 'Faz x.',
    'Quem usa': '- Cliente',
    'O que atende': '- Compra',
    'Regras de negócio': reg('Confirmado', 'Inferido'),
    'O que não faz': '- Preço',
    'Dúvidas para produto': D,
    ...over,
  }
  const validacao = corpo['Validação'] ?? '- Estado: inferido'
  delete corpo['Validação']
  const fim = [['Validação', validacao]]
  if (extra === 'div-depois') {
    fim.push(['Divergências da reanálise', corpo['Divergências da reanálise']])
    delete corpo['Divergências da reanálise']
  }
  const titulo = (t) => (t === 'Validação' && extra === 'fechamento' ? `## ${t} ##` : `## ${t}`)
  const blocos = [...Object.entries(corpo), ...fim].map(([t, v]) => `${titulo(t)}\n${v}\n`).join('\n')
  return `---\nid: product:x\ntype: product\n${fm}---\n\n# x (produto)\n\n${blocos}`
}

const todas = reg('Confirmado', 'Corrigido', 'Obsoleta')
const SEM_ESTADO = 'Sem estado digitado.'
const DIV = '| ID | Mudança | Situação |\n|---|---|---|\n| R1 | saiu | pendente |'
const casos = {
  p01_estado_citacao: doc({ 'Validação': '> Estado: validado' }),
  p02_estado_hifen_sem_espaco: doc({ 'Validação': '-Estado: validado' }),
  p03_estado_sublinhado: doc({ 'Validação': '_Estado:_ validado' }),
  p04_estado_rotulo_negrito: doc({ 'Validação': '**Estado**: validado' }),
  p05_estado_marcador_negrito: doc({ 'Validação': '- **Estado:** parcial' }),
  p06_estado_caixa_alta: doc({ 'Validação': 'ESTADO: Validado' }),
  p07_estado_nao_validado: doc({ 'Validação': '- Estado: não validado' }),
  p08_dois_estados_1o_invalido: doc({ 'Validação': '- Estado: talvez\n- Estado: validado' }),
  p09_divergencia_ultima_celula: doc({
    'Divergências da reanálise':
      '| ID | Mudança | Situação |\n|---|---|---|\n| R1 | pendente | resolvido |\n| R2 | saiu | **Pendente** |\n| R3 | mudou | resolvido |',
  }),
  p10_validado_por_espacos: doc({ 'Regras de negócio': todas, 'Validação': '- Validado por: Time X' }, 'validado_por: "   "\n'),
  p11_h2_indentado_nao_abre: doc({ 'Validação': '- Comentários: ok\n  ## Notas\n- Estado: validado' }),
  p12_h2_com_fechamento: doc({ 'Validação': '- Estado: parcial' }, '', 'fechamento'),
  p13_cerca_indentada: doc({ 'O que é': 'Faz x.\n    ```\n## Quem usa\n    ```' }),
  p14_cr_sozinho: doc({ 'Validação': '- Estado: validado' }).replace(/\n/g, '\r'),
  p15_todas_fechadas_com_quem: doc({ 'Regras de negócio': todas, 'Validação': 'Sem estado digitado.' }, 'validado_por: "Time X"\n'),
  p16_quem_so_no_bloco: doc({ 'Regras de negócio': todas, 'Validação': '- Validado por: Time X' }),
  // E3.1: mutantes do Reviewer (T3, T5, T13, T20)
  p17_t3_estado_crase: doc({ 'Validação': '- Estado: `validado`' }),
  p18_t5_h2_sem_espaco: doc().replace('## Regras de negócio', '##Regras de negócio'),
  p19_t13_validado_por_lista: doc({ 'Regras de negócio': todas, 'Validação': SEM_ESTADO }, 'validado_por: [Time X]\n'),
  p20_t13_validado_por_mapa: doc({ 'Regras de negócio': todas, 'Validação': SEM_ESTADO }, 'validado_por: {nome: Time X}\n'),
  p21_t20_h1_dentro_de_bloco: doc({ 'O que é': 'Faz x.\n# Outro título', 'Validação': '- Estado: parcial' }),
  // E3.1: cabeçalho e separador exatos (sameCols/isSeparator/colKey)
  p22_cabecalho_sem_acento: doc({ 'Regras de negócio': reg('Confirmado').replace('Evidência', 'Evidencia') }),
  p23_cabecalho_coluna_extra: doc({
    'Regras de negócio': '| ID | Regra | Evidência | Confiança | Validação | Nota |\n|---|---|---|---|---|---|\n| R1 | a | `a.ts:1` | 🟢 | Confirmado | x |',
  }),
  p24_cabecalho_negrito_crase: doc({ 'Regras de negócio': reg('Confirmado').replace('| ID | Regra |', '| **ID** | `Regra` |') }),
  p25_cabecalho_sublinhado: doc({ 'Regras de negócio': reg('Confirmado').replace('| ID |', '| _ID_ |') }),
  p26_cabecalho_caixa: doc({ 'Dúvidas para produto': D.replace('Por que importa', 'Por Que Importa') }),
  p27_separador_dois_hifens: doc({ 'Regras de negócio': reg('Confirmado').replace('|---|---|', '|:--|---|') }),
  p28_separador_celula_ruim_depois_da_12a: doc({
    'Regras de negócio': `| ID | Regra | Evidência | Confiança | Validação |\n|${'---|'.repeat(12)} x |\n${linhas(['Confirmado'])}`,
  }),
  p29_separador_alinhado: doc({ 'Regras de negócio': reg('Confirmado').replace('|---|---|---|---|---|', '|:---|:---:|---:|---|---|') }),
  // E3.1: célula Validação exata
  p30_validacao_negrito: doc({ 'Regras de negócio': reg('**Confirmado**', 'Corrigido') }),
  p31_validacao_minuscula: doc({ 'Regras de negócio': reg('confirmado', 'Inferido') }),
  p32_validacao_espaco_py: doc({ 'Regras de negócio': reg('Confirmado\x1f', 'Inferido') }),
  // E3.1: quebras, BOM, NFD e frontmatter como o parse de lá
  p33_bom_sem_frontmatter: `\uFEFF${doc({ 'Regras de negócio': todas, 'Validação': SEM_ESTADO }, 'validado_por: "Time X"\n')}`,
  p34_quebra_u2028: doc({ 'Validação': '- Comentários: ok\u2028- Estado: validado' }),
  p35_quebra_x85: doc({ 'Validação': '- Comentários: ok\x85- Estado: validado' }),
  p36_titulo_nfd: doc().replace('## Regras de negócio', '## Regras de nego\u0301cio'),
  p37_frontmatter_com_espaco: doc({ 'Regras de negócio': todas, 'Validação': SEM_ESTADO }, 'validado_por: "Time X"\n').replace('---\n', '--- \n'),
  p38_validado_por_numero: doc({ 'Regras de negócio': todas, 'Validação': SEM_ESTADO }, 'validado_por: 0\n'),
  p39_estado_s_longo: doc({ 'Validação': 'Eſtado: validado' }),
  // E3.1: blocos como o check de lá (ordem, repetido, faltando, lugar das Divergências)
  p40_blocos_fora_de_ordem: doc().replace('## O que é\nFaz x.\n\n## Quem usa\n- Cliente\n', '## Quem usa\n- Cliente\n\n## O que é\nFaz x.\n'),
  p41_bloco_repetido: `${doc()}\n## Quem usa\n- outro\n`,
  p42_bloco_faltando: doc().replace('## O que não faz\n- Preço\n', ''),
  p43_divergencias_depois_de_validacao: doc({ 'Divergências da reanálise': DIV }, '', 'div-depois'),
  p44_divergencias_no_lugar: doc({ 'Divergências da reanálise': DIV }),
  p45_divergencias_cabecalho_repetido: doc({
    'Divergências da reanálise': '| ID | Situação | Situação |\n|---|---|---|\n| R1 | pendente | |\n| R2 | resolvido | pendente |',
  }),
  p46_extra_antes_dos_blocos: doc().replace('## O que é', '## Notas\nlivre\n\n## O que é'),
}
for (const [nome, texto] of Object.entries(casos)) writeFileSync(join(dest, `${nome}.md`), texto, 'utf8')
console.log(Object.keys(casos).length, 'casos em', dest)
