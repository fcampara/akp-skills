# AKP Viewer v2: grafo com nome e cor + pesquisa e leitura no mesmo app

Data: 2026-12-17 · Status: proposta aprovada em conversa pelo Felipe · Escopo: `packages/viewer`
Versões anteriores, descartadas e arquivadas: wiki própria em React (`…-alternativa-wiki-propria.md`) e wiki com Quartz (`…-alternativa-quartz.md`, com o teste do Quartz).
Spec base do grafo: `2026-08-26-akp-viewer-design.md` (continua valendo onde não for citado aqui).
Nenhum arquivo do viewer ou do corpus foi alterado ao escrever esta spec.

## 0. Decisão em uma frase

**Um app só.** O viewer ganha (1) um grafo desenhado com **Cytoscape.js**, cada nó só com o nome e a cor do tipo, (2) **pesquisa** em todo o corpus com **MiniSearch** sobre o índice que o AKP já gera, e (3) **leitura** do documento num painel, com **react-markdown**. Não há wiki separada, servidor extra nem pré-processador.

Critérios do Felipe: (1) boa para trabalhar com IA, (2) muito usada no mercado, (3) reconhecida, (4) nada recriado do zero. O que escrevemos é a cola entre bibliotecas de mercado e os arquivos que o AKP já produz.

## 1. Ferramentas escolhidas

Dados de 2026-12-17 (API pública do npm e do GitHub, última semana).

| Papel | Escolha | Estrelas · downloads/semana · licença | Por que | Alternativa |
|---|---|---|---|---|
| Desenho do grafo | **Cytoscape.js** + `cytoscape-fcose` | 11,3 mil · 31,8 mi · MIT | Feita para redes de relações; filtros, vizinhança e destaque embutidos; leve para centenas de nós | Sigma.js (WebGL, para dezenas de milhares de nós; mais "pelada") |
| Busca de texto | **MiniSearch** | 6,2 mil · 7,7 mi · MIT | Índice invertido com campos, prefixo, peso e filtro; roda no navegador; tipos TypeScript | Fuse.js (20,5 mil estrelas, 21,9 mi; busca aproximada por varredura, lenta em 5 MB de texto); FlexSearch (13,8 mil; Apache-2.0, API mais complexa) |
| Markdown | **react-markdown** + **remark-gfm** | 16 mil · 65 mi e 83 mi · MIT | Padrão do ecossistema React; não executa HTML bruto por padrão; `remark-gfm` traz as tabelas, que o corpus usa muito (182 arquivos) | `marked`/`markdown-it` com `dangerouslySetInnerHTML` (exige sanitizar) |

Trabalhar com IA: o conteúdo continua markdown em git e o viewer só **lê** o corpus. O agente edita os mesmos arquivos de hoje. Não verifiquei `llms.txt` nem MCP.

Reconhecimento: as três bibliotecas são das mais baixadas de cada categoria. Os números mostram uso, não qualidade.

## 2. O que já existe e o que foi medido

### 2.1 Grafo (protótipo descartável feito no corpus real)

`proto-cy/` na pasta do agente Refinamento (fora do repositório): 229 nós e 584 relações com Cytoscape + `fcose`, fonte do sistema, sem rede externa. Capturas: `proto-cy/img/visao-geral.png` e `proto-cy/img/painel-wiki.png`.

- 294 nós no `nodes.json`; 229 aparecem no desenho (saem os 45 `analysis` e os 20 `document`, que são documentos e não componentes, e as arestas `documents`).
- Painel do protótipo mostrou o texto do documento e a relação com direção; funcionou também a página completa dentro do painel (na spec final, isso vira o painel de leitura da §3.3).

### 2.2 Índice de busca que o AKP já gera

`graph/search-index.json` (5,4 MB, 2.372 trechos): por trecho, `id` do nó, `type`, `domain`, `label`, `path`, `section`, `text` (até 3.938 caracteres) e `search_text` (sem acento, pronto para busca).

**Achados:**

1. **Cobre 289 dos 337 documentos.** Ficam de fora 48: 12 de `fe-digital-packages`, 11 de `libraries`, 9 de `security`, 5 de `fe-digital-cars`, 5 de `fe-digital-charter` e mais alguns. A causa não foi investigada: pode ser índice desatualizado (gerado em 16/12) ou política de exclusão. A P1 resolve antes de prometer "pesquisar tudo".
2. O campo `path` usa barra invertida (`docs\architecture\…`); o viewer normaliza para `/`.
3. O servidor do viewer só entrega `nodes.json`, `edges.json` e `metadata.json` em `/graph/` (lista fechada em `handleKnowledgeRequest.ts`); `search-index.json` e `lint.json` precisam entrar nela.
4. **Defeito no corpus:** `architecture/guides/voacvc-npm-setup.md` tem frontmatter YAML inválido (`- @voacvc-packages` sem aspas; em YAML, `@` no início é reservado). É o único inválido entre 308 e provavelmente é por isso que esse guia está fora do índice.

### 2.3 Frescor

`graph/lint.json` já existe (gerado em 17/12): 48 documentos com 22 ocorrências: `stale` 12, `inferred` 4, `vanished` 3, `broken_links` 2, `no_stamp` 1.

## 3. Arquitetura e telas

```
 graph/nodes.json, edges.json, metadata.json   ┐
 graph/search-index.json, lint.json            ├── servidor do viewer (já existe, lista de arquivos aumenta)
 docs/**/*.md  (via /doc?source=…)             ┘
                    │
                    ▼
   Viewer (React): Cytoscape (grafo) · MiniSearch (busca, no navegador) · react-markdown (leitura)
```

Nada novo no servidor além de liberar `search-index.json` e `lint.json`. O índice de busca é carregado só na primeira pesquisa.

### 3.1 Rotas (estado na URL)

Sem biblioteca de roteamento: `URLSearchParams` + `history.pushState` (valores padrão omitidos).

| URL | Mostra |
|---|---|
| `/` | Grafo com a visão geral |
| `/?focus=<id>` | Focus nesse serviço, tópico ou banco |
| `/?sel=<id>` | Nó selecionado com o painel aberto |
| `/?types=a,b&gcp=…&flow=1&runtime=1&hl=<texto>` | Filtros do grafo (os que existem hoje) |
| `/?doc=<caminho>&sec=<título>` | Leitura do documento (gaveta larga), com o grafo ao fundo |
| `/?q=<texto>&tipo=<type>&dominio=<domain>` | Resultados da pesquisa |
| `/?view=saude` | Saúde do corpus |

### 3.2 Barra e pesquisa

```
┌──────────────────────────────────────────────────────────────────────────────┐
│ AKP Viewer   [ 🔍 Pesquisar em todo o corpus…  Ctrl+K ]   Grafo · Saúde (22)│
├──────────────────────────────────────────────────────────────────────────────┤
│ Escopo ▾  Tipos: ●Serviço ●API ●Banco ●Tópico ●Externo ●Lib ●Conceito ●Domínio│
├───────────────────────────────────────────────┬──────────────────────────────┤
│                                               │ shopping-cart-api-web        │
│            (grafo: só nome + cor)             │ ● Serviço · 8 relações       │
│                                               │ [em dia]                     │
│                                               │ DOCUMENTO  resumo…           │
│                                               │ [Ler documento] [Focus]      │
│                                               │ RELAÇÕES  cart (pertence) …  │
└───────────────────────────────────────────────┴──────────────────────────────┘
```

Pesquisa (Ctrl+K ou `/`): caixa com lista de resultados abaixo, filtros **Tipo** e **Domínio**, trecho com o termo destacado, setas e Enter. Resultado de nó visível: seleciona no grafo. Resultado de documento sem nó (análise, guia, segurança): abre a leitura, com "Ver no grafo" quando o documento descreve um nó.

### 3.3 Leitura do documento

Gaveta larga (até 60% da tela, 720px no mínimo em telas largas) sobre o grafo; Esc fecha.

```
┌─ Leitura ──────────────────────────────────────────────────── ✕ ┐
│ shopping-cart-api-web · análise · domínio: shopping             │
│ [em dia]  repo: shopping-cart-api-web · confiança: validated    │
│ Nesta página: Runtime · Superfície · Integrações · Lacunas      │
│ ───────────────────────────────────────────────────────────────  │
│ # …markdown renderizado: tabelas, código, listas…               │
│ Relações: Chama → … · É chamado por ← …    [Ver no grafo]       │
└──────────────────────────────────────────────────────────────────┘
```

- Cabeçalho com metadados do frontmatter (tipo, domínio, repo, status, confiança) e selo de frescor.
- Links `[[id]]` e `[[tipo:id]]` resolvem pelo id do nó; links relativos `](../x.md)` resolvem pelo caminho atual; se não existir, aparece "link sem destino" em vez de erro. Links externos abrem com `rel="noreferrer"`.
- Tabelas e blocos de código com rolagem horizontal própria, sem estourar a página; sumário "Nesta página" com os títulos.
- HTML bruto no markdown **não** é renderizado (padrão do react-markdown).

### 3.4 Selos de frescor e Saúde do corpus

Fonte: `lint.json`. Mesmos códigos do `lint_knowledge.py`.

| Selo | Código | Gravidade |
|---|---|---|
| Velha: N commits | `stale` | atenção |
| Caminhos citados sumiram | `vanished` | atenção |
| Commit analisado não existe | `unknown_commit` | atenção |
| Divergências pendentes | `pending` | revisar |
| Muito inferido | `inferred` | revisar |
| Sem carimbo | `no_stamp` | revisar |
| Links quebrados | `broken_links` | revisar |
| Em dia | análise sem códigos e `metrics.behind == 0` | ok |
| Sem checagem | análise sem `metrics` | neutro |

Quem não está no `lint.json` fica **sem selo** (o lint de hoje cobre só `analyses/` e links). Nunca se marca "em dia" por falta de dado. Texto e cor sempre juntos (nunca só cor).

Saúde (`?view=saude`): contagem por gravidade e tabela com documento, problema, detalhe e botão "Abrir". Sem `lint.json`: mostra o comando para gerar e nenhum selo.

## 4. Auditoria do grafo atual

`FUE` = skill `frontend-ui-engineering`; `WDG` = `web-design-guidelines`.

| # | Problema | Onde | Regra violada |
|---|---|---|---|
| A1 | Markdown cru em `<pre>` no painel; passa a ser a leitura da §3.3 | `DetailPanel.tsx:478`, `App.css:341` | FUE HTML semântico; WDG Typography |
| A2 | Sem URL: escopo, tipos, arestas, busca, nó e Focus só em `useState`; link e recarga perdem tudo | `App.tsx:56-62` | FUE escada de estado; WDG Navigation & State |
| A3 | Fontes do Google Fonts por CDN, contra "nada externo" | `index.html:7-11` | WDG Performance |
| A4 | Sem `:focus-visible` | `App.css` | WDG Focus States |
| A5 | Chips sem `aria-pressed`; estado só por cor | `Toolbar.tsx:133,141,153` | WDG Accessibility; FUE "color-only state" |
| A6 | Texto de 9 a 11px (selo de hub, chip de stack, rótulos) | `App.css:55,70,82,102,144,196,207,249,308,316,330,374,410,428,452,477` | WDG Typography |
| A7 | Barra única mistura marca, filtros, busca e estatísticas; ajuda só em `title=` | `Toolbar.tsx:73-167` | FUE composição; WDG Touch |
| A8 | "Carregando" e erro sem `role`/`aria-live` e sem tentar de novo | `App.tsx:36-41` | WDG Accessibility |
| A9 | Cores cruas (28 hex no CSS e hex no canvas), sem `color-scheme` | `App.css`, `GraphCanvas.tsx` | WDG Dark Mode; FUE tokens |
| A10 | Arestas animadas sem `prefers-reduced-motion` | `GraphCanvas.tsx` | WDG Animation |
| A11 | Sem `<main>`, sem "pular conteúdo", `h2` sem `h1` | `App.tsx`, `DetailPanel.tsx` | WDG Accessibility |
| A12 | Um só breakpoint (900px) | `App.css:480` | FUE responsivo |
| A13 | Estado vazio do painel com exemplo de domínio ("TB001…") | `DetailPanel.tsx:204-214` | FUE estados vazios; portão "zero nome de domínio" |
| A14 | `word-break: break-all` | `App.css:338` | WDG Content Handling |

Preservar: botões são `<button>`; links de repositório com `rel="noreferrer"`; botão de fechar com `aria-label`; regras de hub, `owns` e Focus em `src/data` com testes.

### 4.1 Decisões de design

- Fonte do sistema, escala mínima 12px, espaçamento em múltiplos de 4, tokens semânticos de cor (nenhum hex fora do arquivo de tokens), `:focus-visible` de 2px, contraste AA (4,5:1; conferir `--muted` sobre `--bg` com ferramenta, está perto de 4,4:1 por conta estimada).
- Carregamento e erro com `role="status"`/`role="alert"` e "Tentar de novo".
- Teclado: lista de resultados do "Destacar" e da pesquisa (setas e Enter) como alternativa ao clique no canvas.
- Responsivo: ≥ 1100px canvas + painel de 360; abaixo de 900px painel vira folha inferior de 45vh e a leitura ocupa a tela; abaixo de 768px os filtros ficam num botão "Filtros".

### 4.2 Grafo: só o nome, cor por tipo

- **Nó:** círculo na cor do tipo; o tamanho cresce com o número de relações (hub se destaca). **Só o nome** como rótulo: na visão geral só hubs e o nó sob o mouse mostram o nome; ao dar zoom, os demais.
- **Cores** (contraste sobre fundo escuro, sempre com o nome do tipo na legenda): serviço azul, API laranja, banco verde, tópico rosa, sistema externo vermelho, biblioteca azul-claro, conceito amarelo, domínio roxo. Ficam nos tokens.
- **Relações:** linha neutra e fina; ao selecionar um nó, ele e os vizinhos ficam em destaque, o resto quase some e as setas de direção aparecem só nas relações do selecionado. O tipo da relação (`uses`, `owns`…) aparece no painel.
- **Legenda = filtro:** botão por tipo, com contagem e `aria-pressed`.
- **Fora do desenho:** `analysis`, `document` e arestas `documents`; chegam pela pesquisa e pelo botão "Ler documento".
- **Nó → documento:** pelo `id` do frontmatter (nós de análise são stubs e apontam para `edges.yaml`). No corpus de exemplo, 221 dos 229 nós visíveis têm documento; os 8 sem documento são 7 domínios e 1 sistema externo, e o painel diz "Sem documento para este nó" com o botão desabilitado.

## 5. Dependências

| Item | Para quê | Observação |
|---|---|---|
| `cytoscape` e `cytoscape-fcose` (MIT) | Desenho e layout do grafo | Entram no `package.json`; saem `@xyflow/react` e `elkjs` quando a G5 estiver pronta. Bundle do protótipo: 1,3 MB sem compressão |
| `minisearch` (MIT) | Busca de texto | Roda no navegador |
| `react-markdown` e `remark-gfm` (MIT) | Leitura do documento | Sem `rehype-raw` (HTML bruto não renderiza) |

Sem `react-router`: o estado na URL usa `URLSearchParams`. Nenhuma chamada externa em tempo de execução.

## 6. Tarefas em ordem de entrega

Convenção: cada tarefa termina com algo que se confere olhando a tela ou rodando um comando. `npm run test` do viewer e os testes do `akp-knowledge` seguem verdes em todas.

### Parte A: pesquisa e leitura

**P1. Índice completo e servidor.**
- Descobrir por que 48 de 337 documentos ficam fora do `search-index.json` e regenerar com a ferramenta do `akp-knowledge` (ou registrar a política de exclusão). Corrigir o frontmatter de `architecture/guides/voacvc-npm-setup.md` (aspas em `@voacvc-packages`) e acrescentar ao `lint_knowledge.py` o código `invalid_frontmatter` (YAML que o parser recusa). Liberar `search-index.json` e `lint.json` em `/graph/`.
- Pronto quando: `GET /graph/search-index.json` e `/graph/lint.json` respondem 200; o índice cobre todos os documentos com frontmatter válido, ou a exclusão está listada com o motivo; um corpus de teste com YAML quebrado de propósito aparece no lint com `invalid_frontmatter`; teste do servidor cobre os dois arquivos novos e continua recusando `..`.

**P2. Pesquisa.**
- Caixa global (Ctrl+K e `/`), índice carregado na primeira pesquisa com aviso "carregando", MiniSearch sobre `search_text` com peso maior em `label`, filtros Tipo e Domínio, trecho com termo destacado; padrão combobox/listbox com `aria-activedescendant`; estado na URL (`?q=&tipo=&dominio=`).
- Pronto quando: "consul" retorna `consul-kv` entre os primeiros e o filtro Tipo reduz a lista; setas e Enter funcionam sem mouse; Enter em nó visível seleciona no grafo, em documento abre a leitura; **medir e registrar** o tempo de carga do índice e da busca (meta: busca < 200 ms depois de carregado); busca sem resultado mostra texto de ajuda, não lista vazia.

**P3. Leitura do documento.**
- Gaveta de leitura (§3.3) com `react-markdown` + `remark-gfm`, cabeçalho de metadados, sumário, links `[[id]]` e relativos resolvidos; carrega por `/doc?source=…`.
- Pronto quando: a maior análise (108 KB) abre em menos de 1 s; tabela e código rolam na horizontal sem estourar a página; `[[svc:x]]` seleciona o nó ou abre o documento; link sem destino mostra "link sem destino"; um `.md` de teste com `<script>` não executa nada; Esc fecha e o foco volta ao elemento que abriu.

**P4. Frescor e Saúde.**
- Selos da §3.4 no painel e na leitura; tela `?view=saude`.
- Pronto quando: com um `lint.json` de teste com um caso de cada código, cada selo aparece com o texto da tabela; a Saúde lista cada caso uma vez, ordenado por gravidade, com "Abrir"; sem `lint.json` mostra o comando e nenhum documento recebe "em dia".

### Parte B: grafo

**G1. Estado do grafo na URL.** `gcpScope`, `selectedTypes`, `flowEdgesOnly`, `includeRuntime`, `selectedId`, `focusServiceId` e o texto de destaque vão para a query (§3.1).
- Pronto quando: entrar em Focus muda a URL para `?focus=<id>`; recarregar volta ao mesmo Focus e nó; Voltar sai do Focus; teste cobre a ida e volta estado ↔ query; testes existentes de `src/data` seguem verdes.

**G2. Higiene do grafo.** Remover o `<link>` do Google Fonts (A3); `:focus-visible`; `aria-pressed` nos chips; nada abaixo de 12px; tokens de cor; `prefers-reduced-motion`; `role="status"/"alert"` com "Tentar de novo"; `<main>` e "pular conteúdo".
- Pronto quando: `rg "fonts.googleapis|fonts.gstatic" packages/viewer` não acha nada; com a aba Network aberta nenhuma requisição sai do domínio local; Tab mostra contorno de foco em cada controle; a árvore de acessibilidade mostra "pressed" nos chips; `rg "#[0-9a-fA-F]{3,6}" packages/viewer/src --glob '!tokens.css'` não acha cor fixa.

**G5. Desenho do grafo com Cytoscape.js.** Trocar `GraphCanvas`/`KnowledgeNode` e `elkLayout` por um canvas Cytoscape conforme a §4.2. Mantém `applyFocusFilters`, regras de hub e `owns`.
- Pronto quando: a visão geral mostra os 8 tipos só com nome e cor; a legenda liga e desliga cada tipo (`aria-pressed`); clicar em nó destaca a vizinhança e esmaece o resto; Focus abre pelo duplo clique e pela URL; testes de `src/data` verdes; `rg "@xyflow|elkjs" packages/viewer` não acha nada; com 229 nós o primeiro desenho aparece em menos de 3 s (medir e registrar).

**G3. Painel do nó.** Tirar `<pre className="md-body">` e `loadMarkdown` do painel. Painel novo: ficha, selo de frescor, resumo do documento (primeiros parágrafos), "Ler documento", "Entrar no Focus" e relações com direção; estado vazio genérico.
- Pronto quando: `rg "md-body|loadMarkdown" packages/viewer/src/components` não acha nada; clicar num nó com documento mostra o resumo em menos de 1 s; nó sem documento mostra a mensagem e o botão desabilitado; `rg -i "TB001|cerc|depositaria" packages/viewer` não acha nada.

**G4. Barra do grafo organizada** (opcional, por último). Grupos rotulados (Escopo, Tipos, Arestas, Destacar), estatísticas no rodapé do canvas, legenda recolhível.
- Pronto quando: a barra cabe em duas linhas a 1280px; escolher um nó pelo "Destacar" só com teclado seleciona e centraliza o nó.

### Ordem

```mermaid
flowchart LR
  P1 --> P2 --> P3 --> P4
  G1 --> G2 --> G5 --> G3 --> G4
  P3 --> G3
  P1 --> P4
  G1 --> P2
```

As duas partes andam em paralelo até G3, que precisa da leitura (P3). Sugestão de primeiro passo: P1 e G1.

## 7. O que muda para o que já foi feito

Sem commit, na árvore do viewer existem arquivos feitos para a versão com Quartz:

| Arquivo | Destino |
|---|---|
| `src/data/urlState.ts` e `urlState.test.ts` | **Ficam**: base da G1 |
| `src/data/wiki.ts` e `wiki.test.ts`, `src/server/handleWikiRequest.ts` e teste, `packages/wiki/`, `skills/akp-knowledge/scripts/build_wiki_content.py`, alterações em `knowledgePlugin.ts` para servir `/wiki/` | **Ficam sem uso** nesta versão. Remover ou guardar numa branch é decisão de quem implementa; nenhuma tarefa acima depende deles |
| Rotas `/knowledge/docs`, `/knowledge/search`, `/knowledge/lint` e `wikiIndex.ts` (versão anterior) | Já descartadas; a pesquisa roda no navegador sobre `search-index.json` |

## 8. Decisões que tomei como padrão

| Tema | Padrão | Alternativa |
|---|---|---|
| Wiki separada | Não; pesquisa e leitura dentro do viewer | Quartz (testado, ver arquivo de alternativa): só se quiserem árvore de pastas ou site público |
| Onde a busca roda | No navegador, sobre o `search-index.json` existente | Endpoint de busca no servidor |
| Leitura | Gaveta larga sobre o grafo | Página própria `/doc/…` |
| Árvore de pastas | Não nesta versão | Lista "Todos os documentos" por tipo, depois |
| Estado na URL | `URLSearchParams` próprio | `react-router` |

## 9. Riscos e não confirmado

- **Cobertura da busca:** 48 de 337 documentos fora do índice hoje; a causa é investigada na P1.
- **Tamanho do índice:** 5,4 MB carregados no primeiro uso; tempo de carga, de criação do índice no MiniSearch e de resposta não foram medidos (viram critério da P2). Se pesar, gerar um índice enxuto (sem o campo `text`) ou servir comprimido.
- **Cytoscape:** o protótipo roda com dados reais, mas não foi testado com teclado e leitor de tela (canvas não é acessível por si; a lista de resultados é a alternativa) nem o tempo de primeiro desenho em máquinas lentas. O layout `fcose` posiciona diferente a cada abertura; se o time quiser mapa estável, fixar a semente ou salvar posições.
- **Leitura de documentos grandes:** análises de até 108 KB com tabelas largas; medir na P3.
- **Wikilinks do corpus** (`[[lib:x]]`, `[[guide:id]]`, 12 arquivos): resolver por id do nó; os que não resolverem aparecem como "link sem destino".
- **Lint só cobre `analyses/` e links**; o selo só aparece onde o lint chega.
- **Segurança:** nenhum conteúdo sai da máquina; sem CDN nem fonte externa depois da G2 (verificar na aba Network, não só por busca de texto).
- O protótipo do grafo e os servidores de teste estão em `proto-cy/` e `proto-wiki/` na pasta do agente Refinamento e podem ser apagados sem efeito no repositório.
