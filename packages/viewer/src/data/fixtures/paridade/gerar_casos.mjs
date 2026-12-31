// Gera os .md de paridade python × viewer (E3 e E3.1: leitura estrita do produto_doc.py).
// Uso (na raiz do akp-skills): node packages/viewer/src/data/fixtures/paridade/gerar_casos.mjs packages/viewer/src/data/fixtures/paridade
// Depois: gerar_esperado.py (resumo e recusa de formato pelo python). Valores fictícios.
import { mkdirSync, writeFileSync } from 'node:fs'
import { join } from 'node:path'

const dest = process.argv[2]
if (!dest) {
  console.error('uso: node gerar_casos.mjs <pasta-destino>')
  process.exit(2)
}
mkdirSync(dest, { recursive: true })

const R = '| ID | Regra | Evidência | Confiança | Validação |\n|---|---|---|---|---|\n'
const linhas = (v) => v.map((x, i) => `| R${i + 1} | Quando a, b. | \`a.ts:${i + 1}\` | 🟢 | ${x} |`).join('\n')
const reg = (...v) => R + linhas(v)
const D = '| ID | Pergunta | Por que importa | Origem |\n|---|---|---|---|\n| D1 | P? | Q | O |'

/** Variações do fim do arquivo: `## Validação ##` ou Divergências depois de Validação. */
const FECHAMENTO = 'fechamento'
const DIV_DEPOIS = 'div-depois'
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
  if (extra === DIV_DEPOIS) {
    fim.push(['Divergências da reanálise', corpo['Divergências da reanálise']])
    delete corpo['Divergências da reanálise']
  }
  const titulo = (t) => (t === 'Validação' && extra === FECHAMENTO ? `## ${t} ##` : `## ${t}`)
  const blocos = [...Object.entries(corpo), ...fim].map(([t, v]) => `${titulo(t)}\n${v}\n`).join('\n')
  return `---\nid: product:x\ntype: product\n${fm}---\n\n# x (produto)\n\n${blocos}`
}

/** Teto de aninhamento do frontmatter (CONTRATO §2 21h40). `n` = níveis de coleção com a raiz. */
const NIVEIS = 100
/** `a: [[…x…]]` com n níveis; `tag` vai antes da lista mais funda (o n-ésimo nível). */
const listaFluxo = (n, tag = '') => `${'['.repeat(n - 2)}${tag}[x${']'.repeat(n - 1)}`
/** `a:` + `- - … x` com n níveis. */
const listaBloco = (n) => `${'- '.repeat(n - 1)}x`
/** Lista e mapa de fluxo alternados, n níveis: `[{b: [{b: x}]}]`. */
const mistaFluxo = (n) => {
  let abre = ''
  let fecha = ''
  for (let i = 0; i < n - 1; i++) {
    abre += i % 2 === 0 ? '[' : '{b: '
    fecha = (i % 2 === 0 ? ']' : '}') + fecha
  }
  return `${abre}x${fecha}`
}
/** Mapas de bloco aninhados, n níveis (a raiz é o 1º): `b:` / `  b:` / … / `b: x`. */
const mapaBloco = (n) =>
  Array.from({ length: n }, (_, i) => `${'  '.repeat(i)}b:${i === n - 1 ? ' x' : ''}\n`).join('')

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
  p12_h2_com_fechamento: doc({ 'Validação': '- Estado: parcial' }, '', FECHAMENTO),
  p13_cerca_indentada: doc({ 'O que é': 'Faz x.\n    ```\n## Quem usa\n    ```' }),
  p14_cr_sozinho: doc({ 'Validação': '- Estado: validado' }).replace(/\n/g, '\r'),
  p15_todas_fechadas_com_quem: doc({ 'Regras de negócio': todas, 'Validação': 'Sem estado digitado.' }, 'validado_por: "Time X"\n'),
  p16_quem_so_no_bloco: doc({ 'Regras de negócio': todas, 'Validação': '- Validado por: Time X' }),
  // E3.1: crase no Estado, H2 sem espaço, validado_por não escalar, H1 dentro de bloco
  p17_estado_crase: doc({ 'Validação': '- Estado: `validado`' }),
  p18_h2_sem_espaco: doc().replace('## Regras de negócio', '##Regras de negócio'),
  p19_validado_por_lista: doc({ 'Regras de negócio': todas, 'Validação': SEM_ESTADO }, 'validado_por: [Time X]\n'),
  p20_validado_por_mapa: doc({ 'Regras de negócio': todas, 'Validação': SEM_ESTADO }, 'validado_por: {nome: Time X}\n'),
  p21_h1_dentro_de_bloco: doc({ 'O que é': 'Faz x.\n# Outro título', 'Validação': '- Estado: parcial' }),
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
  p43_divergencias_depois_de_validacao: doc({ 'Divergências da reanálise': DIV }, '', DIV_DEPOIS),
  p44_divergencias_no_lugar: doc({ 'Divergências da reanálise': DIV }),
  p45_divergencias_cabecalho_repetido: doc({
    'Divergências da reanálise': '| ID | Situação | Situação |\n|---|---|---|\n| R1 | pendente | |\n| R2 | resolvido | pendente |',
  }),
  p46_extra_antes_dos_blocos: doc().replace('## O que é', '## Notas\nlivre\n\n## O que é'),
  // E3.1 r2: frontmatter como o yaml.safe_load (chave repetida vale a última; `<<` mescla)
  p47_frontmatter_chave_repetida_ultima_escalar: doc(
    { 'Regras de negócio': todas, 'Validação': SEM_ESTADO },
    'validado_por: [Time X]\nvalidado_por: Time X\n',
  ),
  p48_frontmatter_chave_repetida_ultima_lista: doc(
    { 'Regras de negócio': todas, 'Validação': SEM_ESTADO },
    'validado_por: Time X\nvalidado_por: [Time X]\n',
  ),
  p49_frontmatter_merge_key: doc({ 'Regras de negócio': todas, 'Validação': SEM_ESTADO }, 'base: &b {validado_por: Time X}\n<<: *b\n'),
  p50_frontmatter_validado_por_so_x1f: doc({ 'Regras de negócio': todas, 'Validação': SEM_ESTADO }, 'validado_por: "\\x1f"\n'),
  p51_frontmatter_validado_por_entre_x1f: doc({ 'Regras de negócio': todas, 'Validação': SEM_ESTADO }, 'validado_por: "\\x1fTime X\\x1f"\n'),
  // E3.1 r2: Divergências antes de Dúvidas e repetida
  p52_divergencias_antes_de_duvidas: doc().replace(
    '## Dúvidas para produto',
    `## Divergências da reanálise\n${DIV}\n\n## Dúvidas para produto`,
  ),
  p53_divergencias_repetidas: doc({ 'Divergências da reanálise': DIV }).replace(
    '## Validação',
    `## Divergências da reanálise\n${DIV}\n\n## Validação`,
  ),
  // E3.1 r2: outras quebras do splitlines e espaços do isspace no título
  p54_quebra_u2029: doc({ 'Validação': '- Comentários: ok\u2029- Estado: validado' }),
  p55_quebra_x1c: doc({ 'Validação': '- Comentários: ok\x1c- Estado: validado' }),
  p56_quebra_x1d: doc({ 'Validação': '- Comentários: ok\x1d- Estado: validado' }),
  p57_quebra_ff: doc({ 'Validação': '- Comentários: ok\f- Estado: validado' }),
  p58_quebra_vt: doc({ 'Validação': '- Comentários: ok\v- Estado: validado' }),
  p59_quebra_x1e: doc({ 'Validação': '- Comentários: ok\x1e- Estado: validado' }),
  p60_titulo_espaco_u3000: doc().replace('## Quem usa', '##\u3000Quem usa'),
  p61_titulo_espaco_x1f: doc().replace('## Quem usa', '##\x1fQuem usa'),
  p62_titulo_h3_nao_e_bloco: doc().replace('## Quem usa', '### Quem usa'),
  p63_estado_espaco_u3000: doc({ 'Validação': '-\u3000Estado:\u3000validado' }),
  // E3.1 r2 (CONTRATO §2 18h05): frontmatter inválido → produto-frontmatter-invalido
  p64_frontmatter_data_invalida: doc({}, 'validado_em: 2024-13-45\n'),
  p65_frontmatter_data_30_fev: doc({}, 'validado_em: 2025-02-30\n'),
  p66_frontmatter_data_hora_invalida: doc({}, 'validado_em: 2024-01-01 25:00:00\n'),
  p67_frontmatter_fuso_24h: doc({}, 'validado_em: 2024-01-01T10:00:00+24:00\n'),
  p68_frontmatter_data_na_lista: doc({}, 'datas: [2024-01-01, 2023-02-29]\n'),
  p69_frontmatter_yaml_quebrado: doc({}, 'validado_por: [Time X\n'),
  p70_frontmatter_data_entre_aspas: doc({}, 'validado_em: "2024-13-45"\n'),
  p71_frontmatter_29_fev_bissexto: doc({}, 'validado_em: 2024-02-29\n'),
  p72_frontmatter_data_um_digito: doc({}, 'validado_em: 2024-13-5\n'),
  p73_frontmatter_ano_zero: doc({}, 'validado_em: 0000-01-01\n'),
  p74_frontmatter_data_com_tag_str: doc({}, 'validado_em: !!str 2024-13-45\n'),
  p75_frontmatter_tag_desconhecida: doc({}, 'validado_em: !foo 2024-01-01\n'),
  // E3.1 r3 (CONTRATO §2 19h55): sonda q01–q18 do Reviewer (Shared/review/AKP-ABA-PRODUTO/E3-1-r2-probe-tags)
  p76_sonda_q01_int_abc: doc({}, 'validado_em: !!int abc\n'),
  p77_sonda_q02_float_x: doc({}, 'validado_em: !!float x\n'),
  p78_sonda_q03_bool_maybe: doc({}, 'validado_em: !!bool maybe\n'),
  p79_sonda_q04_timestamp_abc: doc({}, 'validado_em: !!timestamp abc\n'),
  p80_sonda_q05_timestamp_impossivel: doc({}, 'validado_em: !!timestamp 2024-13-45\n'),
  p81_sonda_q06_null_x: doc({}, 'validado_em: !!null x\n'),
  p82_sonda_q07_binary_invalido: doc({}, 'validado_em: !!binary @@@\n'),
  p83_sonda_q08_int_0x1g: doc({}, 'validado_em: !!int 0x1G\n'),
  p84_sonda_q09_str_data_impossivel: doc({}, 'validado_em: !!str 2024-13-45\n'),
  p85_sonda_q10_int_12: doc({}, 'validado_em: !!int 12\n'),
  p86_sonda_q11_map_vazio: doc({}, 'validado_em: !!map {}\n'),
  p87_sonda_q12_seq_abc: doc({}, 'validado_em: !!seq abc\n'),
  p88_sonda_q13_set: doc({}, 'validado_em: !!set {a}\n'),
  p89_sonda_q14_omap: doc({}, 'validado_em: !!omap [a]\n'),
  p90_sonda_q15_python_name: doc({}, 'validado_em: !!python/name:os.system\n'),
  p91_sonda_q16_data_hora_impossivel: doc({}, 'validado_em: 2024-13-45T10:00:00\n'),
  p92_sonda_q17_octal: doc({}, 'validado_em: 0o17\n'),
  p93_sonda_q18_sublinhado: doc({}, 'validado_em: 1_000\n'),
  // E3.1 r3: tabela "deve aceitar / deve rejeitar" do adendo 19h55
  p94_frontmatter_data_valida: doc({}, 'validado_em: 2025-01-31\n'),
  p95_frontmatter_data_valida_entre_aspas: doc({}, 'validado_em: "2025-01-31"\n'),
  p96_frontmatter_exclamacao_no_fim: doc({}, 'titulo: "Oi!"\n'),
  p97_frontmatter_exclamacao_no_meio: doc({}, 'titulo: a!b\n'),
  p98_frontmatter_exclamacao_entre_aspas: doc({}, 'titulo: "!importante"\n'),
  p99_frontmatter_tag_em_item_de_lista: doc({}, 'sources:\n  - !x\n'),
  p100_frontmatter_tag_em_mapa_fluxo: doc({}, 'extra: {a: !!str b}\n'),
  p101_frontmatter_tag_em_lista_fluxo: doc({}, 'extra: [!x]\n'),
  p102_frontmatter_exclamacao_entre_aspas_depois_de_dois_pontos: doc({}, 'nota: "a: !b"\n'),
  p103_frontmatter_comentario_com_exclamacao: doc({}, '# !x\n'),
  p104_frontmatter_exclamacao_em_comentario_de_fim: doc({}, 'chave: x # !y\n'),
  p105_frontmatter_exclamacao_em_bloco_dobrado: doc({}, 'nota: >\n  !x\n'),
  p106_frontmatter_tag_com_bom: doc({}, 'titulo: !\uFEFFx\n'),
  p107_frontmatter_tag_com_u3000: doc({}, 'titulo: !\u3000x\n'),
  // E3.1 r3: erros que só o PyYAML acusava (âncora repetida, chave lista/mapa, NON_PRINTABLE, merge)
  p108_frontmatter_ancora_repetida: doc({}, 'a: &x 1\nb: &x 2\n'),
  p109_frontmatter_ancora_e_alias: doc({}, 'a: &x 1\nb: *x\n'),
  p110_frontmatter_chave_lista: doc({}, '? [a, b]\n: x\n'),
  p111_frontmatter_chave_lista_fluxo: doc({}, '[a, b]: x\n'),
  p112_frontmatter_chave_mapa_fluxo: doc({}, '{a: 1}: x\n'),
  p113_frontmatter_chave_alias_de_lista: doc({}, 'l: &l [a]\n? *l\n: x\n'),
  p114_frontmatter_chave_alias_de_escalar: doc({}, 's: &s k\n? *s\n: x\n'),
  p115_frontmatter_x1f_cru_na_chave: doc({}, 'a\x1fb: x\n'),
  p116_frontmatter_x7f_cru: doc({}, 'nota: a\x7fb\n'),
  p117_frontmatter_xa0_cru: doc({}, 'nota: a\xa0b\n'),
  p118_frontmatter_x07_cru_entre_aspas: doc({}, 'nota: "a\x07b"\n'),
  p119_frontmatter_merge_de_numero: doc({}, '<<: 5\n'),
  p120_frontmatter_merge_de_lista_de_numero: doc({}, '<<: [5]\n'),
  p121_frontmatter_merge_de_alias_de_lista: doc({}, 'l: &l [a]\n<<: *l\n'),
  // E3.1 r3 (CONTRATO §2 correção 20h35): furos da regex por linha (q19–q26), recusados pela regra estrutural
  p122_furo_q19_ancora_antes_de_null: doc({}, 'a: &x !!null x\n'),
  p123_furo_q20_ancora_antes_de_timestamp: doc({}, 'a: &x !!timestamp 2024-13-45\n'),
  p124_furo_q21_ancora_antes_de_omap: doc({}, 'a: &x !!omap [a]\n'),
  p125_furo_q22_tag_em_chave_complexa: doc({}, '? !!str k\n: v\n'),
  p126_furo_q23_tag_com_12_espacos_na_linha: doc({}, `a:\n${' '.repeat(12)}!!null x\n`),
  p127_furo_q24_tag_com_11_espacos_depois_do_dois_pontos: doc({}, `a:${' '.repeat(11)}!!null x\n`),
  p128_furo_q25_ancora_antes_de_tag_em_fluxo: doc({}, 'a: [x, &y !!null z]\n'),
  p129_furo_q26_tag_verbatim: doc({}, 'a: !<tag:x,2000:y> v\n'),
  p130_frontmatter_sem_tag_com_ancora_alias_merge: doc(
    {},
    'a: 1\nb: [x, 2024-01-01]\nc: {d: e}\n<<: {f: g}\nh: &k v\ni: *k\nj: ~\nk: yes\nl: 0o17\n? m\n: n\no: |\n  x\n',
  ),
  // Teto de 100 níveis de coleção (CONTRATO §2 21h40); `n` conta a raiz do frontmatter.
  p131_aninhamento_100_fluxo: doc({}, `a: ${listaFluxo(NIVEIS)}\n`),
  p132_aninhamento_100_bloco: doc({}, `a:\n  ${listaBloco(NIVEIS)}\n`),
  p133_aninhamento_101_fluxo: doc({}, `a: ${listaFluxo(NIVEIS + 1)}\n`),
  p134_aninhamento_101_bloco: doc({}, `a:\n  ${listaBloco(NIVEIS + 1)}\n`),
  p135_aninhamento_100_com_tag_no_100: doc({}, `a: ${listaFluxo(NIVEIS, '!!seq ')}\n`),
  p136_aninhamento_101_com_tag_no_101: doc({}, `a: ${listaFluxo(NIVEIS + 1, '!!seq ')}\n`),
  p137_largo_e_raso_10000_chaves: doc({}, Array.from({ length: 10_000 }, (_, i) => `k${i}: ${i}\n`).join('')),
  p138_aninhamento_100_mapa_e_lista_fluxo: doc({}, `a: ${mistaFluxo(NIVEIS)}\n`),
  p139_aninhamento_101_mapa_e_lista_fluxo: doc({}, `a: ${mistaFluxo(NIVEIS + 1)}\n`),
  p140_aninhamento_100_mapa_bloco: doc({}, mapaBloco(NIVEIS)),
  p141_aninhamento_101_mapa_bloco: doc({}, mapaBloco(NIVEIS + 1)),
  p142_frontmatter_aspas_simples_com_comentario_exclamacao: doc({}, "a: 'x' # !y\n"),
  p143_aninhamento_alias_nao_abre_nivel: doc({}, `l: &l ${listaFluxo(NIVEIS)}\nm: [*l]\n`),
}
for (const [nome, texto] of Object.entries(casos)) writeFileSync(join(dest, `${nome}.md`), texto, 'utf8')

/** Valores de `dataImpossivelPy`; o veredito sai do python (`load_yaml("v: " + valor)`), em esperado.json `_datas`. */
const datas = [
  '2024-13-45', '2025-02-30', '2023-02-29', '1900-02-29', '2024-00-10', '2024-04-31', '0000-01-01',
  '2024-01-01 25:00:00', '2024-01-01 24:00:00', '2024-01-01 10:60:00', '2024-01-01t10:00:60',
  '2024-01-01T10:00:00+24:00', '2024-01-01 10:00:00+24', '2024-01-01T10:00:00-23:60', '2024-01-01T23:59:60',
  '2024-2-30 10:00:00', '2024-2-30', '2024-02-29', '2000-02-29', '2024-12-31', '9999-12-31', '2024-1-5',
  '2024-1-5 1:00:00', '2024-01-01 23:59:59', '2024-01-01T10:00:00+23', '2024-01-01T10:00:00+23:59',
  '2024-01-01T10:00:00-1:99', '2024-01-01T10:00:00.1234567Z', '2024-01-01 10:00:00 Z', '2024-01-01 10:00:00 +5',
  'x2024-13-45', '2024-13-45x',
]
writeFileSync(join(dest, 'datas.json'), `${JSON.stringify(datas, null, 2)}\n`, 'utf8')
console.log(Object.keys(casos).length, 'casos e', datas.length, 'datas em', dest)
