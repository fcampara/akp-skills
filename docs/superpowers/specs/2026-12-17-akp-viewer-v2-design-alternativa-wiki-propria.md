# [DESCARTADA] AKP Viewer v2: wiki própria em React (alternativa)

> **Descartada em 2026-12-17.** Felipe pediu para não recriar do zero e usar ferramenta de mercado. A spec vigente é `2026-12-17-akp-viewer-v2-design.md` (Quartz). Este arquivo fica só como registro do que a wiki própria exigiria, para comparar esforço.

Data: 2026-12-17 · Status: proposta para aprovação · Escopo: `packages/viewer`
Spec anterior: `2026-08-26-akp-viewer-design.md` (continua valendo onde não for citado aqui).
Só leitura do código atual; nenhum arquivo do viewer foi alterado ao escrever esta spec.

## 0. Resumo

Hoje o viewer é uma tela só: grafo + painel lateral que mostra o markdown cru dentro de um `<pre>`. A v2 vira um app com **4 áreas** e URL própria para cada uma:

| Área | Rota | Para quê |
|---|---|---|
| Wiki | `/wiki/...` | Ler as páginas (337 páginas no corpus de exemplo), com árvore, links clicáveis, relações e selo de frescor |
| Busca | `/search` | Uma busca só em todo o conteúdo, com filtro de tipo e domínio |
| Grafo | `/graph` | O grafo atual (Focus, hubs, facade `owns`, filtros de tipo), agora com estado na URL |
| Saúde do corpus | `/health` | Resultado do lint de frescor: o que está velho, quebrado ou pendente |

Regras que não mudam: tudo local (zero serviço externo, zero CDN), um contexto por processo, código genérico (nada de nome de empresa), Focus/hubs/facade `owns`/filtros do grafo intactos.

O que a pesquisa nos arquivos mostrou e pesa nas decisões:

- O corpus de exemplo tem **337 `.md`**: 62 serviços, 59 sistemas externos, ~54 bibliotecas, 45 análises, 28 documentos, 23 APIs, 16 conceitos, 15 bancos, 4 tópicos (contagem por `type:` no frontmatter) e 12 pós-mortems de bugfix. **29 arquivos não têm frontmatter**.
- **182 arquivos têm tabela** (GFM é obrigatório) e há ~566 cercas de código (`js`, `ts`, `bash`, `ini`, `json`). Nenhum mermaid.
- Análises chegam a **108 KB** (`fe-react-corp-charter-busing-shopping.md`): a página precisa de índice lateral (TOC) e render rápido.
- 12 arquivos usam **wikilinks** `[[id]]`, `[[tipo:id]]`; os demais usam links relativos `](../x.md)`. Alguns apontam para arquivo fora de `docs/` ou inexistente (o lint já conta como "link quebrado").
- O nó de uma análise tem `attrs.stub: true` e `source: docs/architecture/graph/edges.yaml`. Logo **a ligação doc ↔ nó tem de ser pelo `id` do frontmatter, não por `node.source`**.
- 673 arestas em 11 tipos (`integrates_with` 194, `belongs_to` 169, `uses` 93, `references` 78, `documents` 69, `contains` 35, `owns` 24, `supersedes` 5, `consumes` 3, `depends_on` 2, `publishes` 1). 140 são `inferred`.
- `lint_knowledge.py --write` grava `graph/lint.json` com `docs["docs/....md"] = {kind, codes[], warns[], info[], metrics{}}`. Códigos: `stale`, `vanished`, `unknown_commit`, `pending`, `inferred`, `no_stamp`, `broken_links`.

## 1. Auditoria da tela atual

Formato: onde está, regra violada. `FUE` = skill `frontend-ui-engineering`; `WDG` = `web-design-guidelines/references/command.md`.

| # | Problema | Onde | Regra violada |
|---|---|---|---|
| A1 | Markdown aparece cru em `<pre>` monoespaçado 12px: sem títulos, tabelas, código, nem links clicáveis. 182 docs têm tabela e ficam ilegíveis | `DetailPanel.tsx:478`, `App.css:341` | FUE "semantic HTML / hierarquia de títulos"; WDG Typography e Content Handling |
| A2 | Não existe rota. Escopo GCP, tipos, arestas, busca, nó selecionado e Focus vivem só em `useState`; recarregar ou mandar o link perde tudo | `App.tsx:56-62` | FUE escada de estado ("estado de filtro na URL"); WDG Navigation & State ("URL reflete o estado") |
| A3 | Fontes carregadas do Google Fonts (CDN externa). Contraria "nada externo" e falha offline sem avisar | `index.html:7-11` | WDG Performance (recurso externo bloqueante); requisito do produto |
| A4 | Nenhum `:focus-visible` no CSS. Só o contorno padrão do navegador, que some em fundos coloridos (chips, nós) | `App.css` (inteiro) | WDG Focus States; FUE navegação por teclado |
| A5 | Chips de tipo e "Arestas" são `<button>` sem `aria-pressed`; o estado ligado/desligado só aparece pela cor | `Toolbar.tsx:133`, `:141`, `:153` | WDG Accessibility (estado exposto); FUE "color-only state" |
| A6 | Texto de 9 a 11px em dezenas de regras (selo de hub 9px, chip de stack 9px, rótulos em caixa alta 11px) | `App.css:55,70,82,102,144,196,207,249,308,316,330,374,410,428,452,477` | WDG Typography; FUE hierarquia tipográfica |
| A7 | Uma barra só mistura marca, escopo GCP, layout, busca, chips, "Arestas" e estatísticas. A ajuda mora em `title=` (tooltip), que não existe em toque nem para leitor de tela | `Toolbar.tsx:73-167` (`title` em `:80,92,107,137,145`) | FUE composição / divulgação progressiva; WDG Touch e Accessibility |
| A8 | "Carregando grafo…" e o erro são um `div` sem `role`/`aria-live`, sem botão de tentar de novo | `App.tsx:36-41`, `App.css:492` | WDG Accessibility (live region); FUE estados de loading e erro |
| A9 | Cores cruas (28 hex em `App.css`; mais hex em `GraphCanvas.tsx` no fundo e no MiniMap) e sem `color-scheme`/tema escuro. `--muted` (#64748b) sobre `--bg` (#f4f6f8) fica perto de 4,4:1 (estimado; conferir com ferramenta), abaixo de 4,5:1 | `App.css`, `GraphCanvas.tsx` | WDG Dark Mode & Theming; FUE tokens semânticos e contraste AA |
| A10 | Arestas animadas por padrão e `fitView` animado, sem respeitar `prefers-reduced-motion` | `GraphCanvas.tsx` (`animated: e.animated ?? true`, `fitView({duration:220})`) | WDG Animation |
| A11 | Sem `<main>`, sem link "pular para o conteúdo", `h2` no painel sem nenhum `h1` | `App.tsx`, `DetailPanel.tsx` | WDG Accessibility; FUE HTML semântico |
| A12 | Um único breakpoint (900px) que joga o painel para baixo com 40vh; não há desenho para 320/768 | `App.css:480` | FUE responsivo em 320/768/1024/1440 |
| A13 | Estado vazio do painel ensina com exemplo específico de um domínio (fluxo "TB001 → issue.topic…"). O viewer deve ser genérico | `DetailPanel.tsx:204-214` | FUE estados vazios úteis; portão "zero nome de domínio" da spec de 2026-08-26 |
| A14 | `word-break: break-all` quebra ids no meio de palavra | `App.css:338` | WDG Content Handling |
| A15 | A busca da barra só destaca nós do grafo; não procura no conteúdo das páginas | `Toolbar.tsx:124` | Requisito do Felipe (busca única) |
| A16 | Linhas de conexão mostram id técnico em fonte de 10px como texto de apoio; o nome legível fica em segundo plano | `DetailPanel.tsx` (`conn-row`), `App.css:374` | FUE hierarquia; WDG Typography |

O que está certo e deve ser preservado: botões são `<button>` de verdade; links de repositório usam `rel="noreferrer"`; botão de fechar do painel tem `aria-label`; `loadGraph` falha com mensagem acionável; regras de domínio (hubs só por `attrs`, facade `owns`) estão em `src/data` com testes.

## 2. Arquitetura de informação e navegação

### 2.1 Mapa de rotas

Roteador de cliente (`react-router`, ver §5). Os endpoints do servidor continuam em `/knowledge/*`, sem conflito.

| Rota | Tela | Estado na URL |
|---|---|---|
| `/` | Redireciona para `/wiki` | (nenhum) |
| `/wiki` | Início da wiki: árvore + resumo do corpus (contagem por tipo, 10 páginas mais recentes, atalho para Saúde) | `?group=type\|domain` (agrupamento da árvore) |
| `/wiki/<caminho sem docs/ e sem .md>` | Página. Ex.: `/wiki/architecture/services/alerts-webhook#formato` | `#<slug do título>` |
| `/search` | Busca | `?q=&type=a,b&domain=x` |
| `/graph` | Grafo (a tela de hoje) | `?focus=<id>&sel=<id>&types=a,b&gcp=<familia>&flow=1&runtime=1&hl=<texto>` |
| `/health` | Saúde do corpus | `?code=stale&type=analysis&sort=sev` |
| `*` | "Página não encontrada" com busca sugerida | |

Regras de URL:

- O caminho da wiki é o **caminho real do arquivo** (menos `docs/` e `.md`). Assim um link relativo `../apis/x.md` se resolve com a mesma conta de caminho do sistema de arquivos e o link é estável, copiável e legível.
- Valores padrão não vão para a query (`flow=1` é o padrão e some da URL; só aparece quando o usuário muda).
- Trocar filtro usa `replace`; abrir página, nó ou busca nova usa `push` (o botão Voltar funciona).
- `/graph?focus=svc:x` abre direto no Focus daquele nó, igual a hoje quando se dá duplo clique.

### 2.2 Casca do app (em todas as telas)

- `<a class="skip">Pular para o conteúdo</a>` como primeiro foco; `<header>` com marca, `<nav aria-label="Principal">` (links reais com `aria-current="page"`, não `role=tab`), caixa de busca global, carimbo do corpus ("grafo gerado em …") e `<main id="main" tabindex="-1">`.
- Item "Saúde do corpus" mostra contador de páginas em "Atenção" quando o lint existe; sem lint, mostra nada (não finge zero).
- Busca global: tecla `/` ou `Ctrl+K` foca; `Enter` vai para `/search?q=`. Não abre dropdown de sugestões na v2.
- Troca de rota move o foco para o `h1` da tela nova e atualiza `document.title` ("Página · AKP").

### 2.3 O que vai onde

| Informação | Onde fica |
|---|---|
| Ler documentação | Wiki |
| Descobrir página por palavra | Busca |
| Ver topologia, fluxo, hubs, Focus | Grafo |
| Saber o que está velho/quebrado | Saúde (lista) + selo na página, na busca e na árvore |
| Relações Chama / É chamado por / Contém | Painel da página (wiki) e lista de conexões do painel do grafo |
| Texto longo do markdown | **Só na wiki.** O painel do grafo deixa de renderizar markdown e ganha o botão "Abrir página na wiki" |
| Estatísticas (nós/arestas) | Rodapé do canvas do grafo e cartões da Saúde, saem da barra |

### 2.4 Ligação grafo ↔ wiki

- Chave: `id` do frontmatter (`svc:x`, `analysis:x`…). Índice em memória `idParaPath` e `pathParaId` montado de `/knowledge/docs`; nó sem página fica sem botão "Abrir na wiki" (texto: "Sem página própria").
- Wiki → Grafo: botão **"Ver no grafo"** no cabeçalho da página.
  - Ids que o Focus aceita (`svc:`, `layout:`, `db:`, `topic:`): abre `/graph?focus=<id>`.
  - Outros tipos que existem no grafo (`analysis:`, `lib:`, `api:`, `concept:`…): abre `/graph?sel=<id>` (nó selecionado com o painel, sem Focus).
  - Doc sem nó: botão desabilitado com `aria-describedby` explicando "Esta página não é um nó do grafo".
- Grafo → Wiki: botão "Abrir página" no painel do nó; link de cada conexão leva à wiki quando existe página, senão seleciona no grafo.
- Análise de um serviço: o nó `svc:x` tem aresta `documents` vinda de `analysis:x`; a página do serviço mostra "Análise técnica" como primeiro item da seção Documentos.

## 3. Wireframes

### 3.1 Wiki: página

```
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ AKP  [Wiki]  Busca  Grafo  Saúde do corpus (12)           ┌─ Buscar em tudo…   / ─┐  │
├─────────────────┬──────────────────────────────────────────────┬───────────────────────┤
│ Agrupar: Tipo ▾ │ Wiki › Serviços › alerts-webhook             │ NESTA PÁGINA          │
│ ┌─────────────┐ │                                              │ ● Destino dos alertas │
│ │ Filtrar…    │ │ Webhook de alertas do Saúde das Aplicações   │   Formato             │
│ └─────────────┘ │  (h1)                                        │   Configuração        │
│ ▾ Serviços 62   │ [Sistema externo] [platform] [Inferida]      │                       │
│   ▸ alerts-web… │ [Em dia ✓]  Atualizada 2026-10-30            │ RELAÇÕES              │
│   ▸ api-voa-…   │ [Ver no grafo]  [Copiar link]                │ Chama (3)             │
│ ▸ Análises 45   │ ───────────────────────────────────────────  │  • svc:shopping-apps… │
│ ▸ Bibliotecas 54│ Destino dos alertas do monitor do            │  • Slack (externo)    │
│ ▸ APIs 23       │ `svc:shopping-apps-health`…                  │ É chamado por (1)     │
│ ▸ Bancos 15     │                                              │  • …                  │
│ ▸ Sist. ext. 59 │ ┌──────────────┬─────────────────────────┐   │ Contém (0)            │
│ ▸ Conceitos 16  │ │ Host         │ Payload                 │   │ Pertence a (1)        │
│ ▸ Pós-mortems 12│ │ hooks.slack… │ Slack blocks            │   │ Documentos (1)        │
│ ▸ Sem tipo 29   │ └──────────────┴─────────────────────────┘   │  • Análise técnica    │
│                 │ (tabela com rolagem horizontal se não couber)│                       │
└─────────────────┴──────────────────────────────────────────────┴───────────────────────┘
```

Detalhes:

- Coluna central limitada a ~72 caracteres de largura de leitura; tabelas e blocos de código rolam na horizontal dentro do próprio bloco.
- Selos do cabeçalho: tipo (texto), domínio, confiança (`validated` = "Validada", `inferred` = "Inferida"), **frescor** (§3.4 define os estados). Sempre ícone + texto.
- "Nesta página" (TOC) lista `h2` e `h3`; o item atual é marcado com `aria-current="location"` conforme a rolagem.
- Relações: cada item mostra o **nome legível**, o tipo em chip e, quando a aresta é `inferred`, o texto "inferida". Mais de 8 itens: "Mostrar todas (N)". Item com página vai para a wiki; item sem página abre no grafo.
- Mapeamento dos tipos de aresta (fonte: `graph/edges.json`; o filtro de aresta `via` do viewer não entra aqui):

| Grupo na tela | Arestas |
|---|---|
| Chama | saída de `integrates_with`, `uses`, `consumes`, `depends_on`, `publishes`, `reads`, `updates`, `produces`, `processes` |
| É chamado por | entrada dos mesmos tipos |
| Contém | saída de `contains`, `owns` |
| Pertence a | saída de `belongs_to` + entrada de `contains`, `owns` |
| Documentos | `documents` nos dois sentidos |
| Relacionadas | `references` e `supersedes` (rótulo "Substitui" / "Substituída por") |

- Grupo sem itens não aparece (exceto os três pedidos, que mostram "(0)" para deixar claro que foi checado).

### 3.2 Busca

```
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ AKP  Wiki  [Busca]  Grafo  Saúde do corpus (12)                                        │
├────────────────────────────────────────────────────────────────────────────────────────┤
│  Buscar                                                                                │
│  ┌──────────────────────────────────────────────────────────────┐                      │
│  │ consul                                                    ✕  │                      │
│  └──────────────────────────────────────────────────────────────┘                      │
│  Tipo: [Serviços ✓] [Análises ✓] [Bibliotecas] [APIs] [Bancos] [Conceitos] [+3]        │
│  Domínio: [Todos ▾]                                         23 resultados para “consul”│
│ ─────────────────────────────────────────────────────────────────────────────────────  │
│  Análise técnica de api-voa-imagens-destinos                         [Análise] [velha] │
│  analyses › api-voa-imagens-destinos                                                   │
│  …lê a chave do **Consul** em `corp-site-app/…/img.config` e…                          │
│ ─────────────────────────────────────────────────────────────────────────────────────  │
│  Consul no QA paralelo                                                  [Conceito]     │
│  …                                                                                     │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

- Resultado é link para a página (com `#âncora` se o servidor devolver a seção).
- Trecho com o termo em `<mark>` (montado no cliente a partir de intervalos, sem `dangerouslySetInnerHTML`).
- Filtros são chips com `aria-pressed`; "+3" abre o resto. Estado vai para a URL.
- Contagem em `aria-live="polite"`. Busca com debounce de 200 ms e cancelamento da requisição anterior (`AbortController`).
- Estados: vazio (sem termo) mostra os tipos com contagem clicável; sem resultado mostra "Nenhuma página com “x”" + botão "Limpar filtros" + dica de grafia; erro mostra mensagem e "Tentar de novo".

### 3.3 Grafo

```
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ AKP  Wiki  Busca  [Grafo]  Saúde do corpus (12)                  ┌─ Buscar em tudo… ─┐ │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ Escopo: [Projeto GCP ▾] [Layout ▾]   Tipos: [API ✓][Banco ✓][Serviço ✓][Tópico ✓]      │
│ Arestas: (•) Só fluxo ( ) Todas  [Runtime ✓]   Destacar: [__________]   [Legenda ▸]    │
├──────────────────────────────────────────────────────────────┬─────────────────────────┤
│                                                              │ svc:alerts-webhook   ✕  │
│                                                              │ Serviço · platform      │
│            ┌───────┐        ┌────────┐                       │ [Em dia ✓]              │
│            │ topic │──────▶ │ service│                       │ [Abrir página]          │
│            └───────┘        └────────┘                       │ [Entrar no Focus]       │
│                                │                             │ ──────────────────────  │
│                                ▼                             │ Dependências            │
│                            ┌────────┐                        │  • APIs …               │
│                            │  api   │                        │ Conexões (fluxo)        │
│                            └────────┘                        │  • …                    │
│                                                              │ Ficha: deploy, stack…   │
│ 62 serviços · 673 arestas · gerado 2026-12-16 19:00   [mini] │                         │
└──────────────────────────────────────────────────────────────┴─────────────────────────┘
```

- Barra reorganizada em 2 linhas com grupos rotulados (Escopo, Tipos, Arestas, Destacar). Marca e estatísticas saem dela.
- O painel do nó mostra ficha (tipo, domínio, selo de frescor, `deploy`, stack, repositório, infra), Dependências, Consumidores do hub, Próximo no fluxo e Conexões, **sem markdown cru**. Texto longo: "Abrir página".
- Em Focus, a barra mostra "Focus: <nome> · [Sair do Focus]" no lugar dos filtros de escopo, como hoje.
- Estado vazio do painel é genérico: "Selecione um nó para ver a ficha. Duplo clique em serviço, tópico ou banco abre o Focus." (sem exemplo de domínio).
- "Destacar" mostra a lista de até 8 nós encontrados abaixo do campo (listbox, setas + Enter selecionam o nó). É a alternativa de teclado ao clique no canvas.

### 3.4 Saúde do corpus

```
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ AKP  Wiki  Busca  Grafo  [Saúde do corpus (12)]                                        │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ Saúde do corpus                                                                        │
│ Lint gerado em 2026-12-17 09:12 · para atualizar: lint_knowledge.py --context <raiz>   │
│ --write                                                                                │
│                                                                                        │
│ ┌──────────────┐ ┌──────────────┐ ┌──────────────┐ ┌──────────────┐                    │
│ │ ⚠ Atenção 12 │ │ ◔ Revisar 21 │ │ ✓ Em dia 18  │ │ ? Sem checagem│                   │
│ └──────────────┘ └──────────────┘ └──────────────┘ └──────────────┘                    │
│ Problema: [Todos ▾]  Tipo: [Todos ▾]            Ordenar: [Gravidade ▾]                 │
│ ┌────────────────────────┬─────────────────────┬───────────────────────────┬─────────┐ │
│ │ Página                 │ Problema            │ Detalhe                   │ Abrir   │ │
│ ├────────────────────────┼─────────────────────┼───────────────────────────┼─────────┤ │
│ │ fe-react-corp-busing…  │ ⚠ Velha             │ 84 commits e 210 arquivos │ Página  │ │
│ │                        │ ⚠ Caminhos sumiram  │ 5 caminhos citados: …     │         │ │
│ │ api-voa-imagens-dest…  │ ◔ Muito inferido    │ 14 Inferido x 3 Confirmado│ Página  │ │
│ └────────────────────────┴─────────────────────┴───────────────────────────┴─────────┘ │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

Selos de frescor (um vocabulário só, usado na wiki, busca, árvore e grafo):

| Selo (texto + ícone) | Quando | Gravidade |
|---|---|---|
| "Velha: N commits" | `codes` tem `stale` (usa `metrics.behind`, `metrics.changed`) | Atenção |
| "Caminhos sumiram" | `vanished` (usa `metrics.vanished`) | Atenção |
| "Commit analisado não existe" | `unknown_commit` | Atenção |
| "Divergências pendentes" | `pending` | Revisar |
| "Muito inferido" | `inferred` | Revisar |
| "Sem carimbo" | `no_stamp` | Revisar |
| "Links quebrados" | `broken_links` (usa `metrics.broken_links`) | Revisar |
| "Em dia" | `kind = analysis`, sem `codes`, `metrics.behind === 0` | OK |
| "Sem checagem" | análise sem `metrics` (clone local ausente; ver `info`) | Neutro |
| (sem selo) | página que o lint não cobre (só `analyses/` e links) | |

Regras:

- Vários códigos na mesma página: o selo principal é o de maior gravidade na ordem da tabela; os demais aparecem como "+N" que expande uma lista dentro de um `<details>` simples.
- O selo nunca depende só de cor: ícone + palavra, e `title` repete o detalhe de `warns[]` (o texto completo está na página, não só no tooltip).
- `lint.json` ausente: a Saúde mostra "O lint ainda não rodou neste contexto" + o comando; o resto do app funciona sem selos.
- "Em dia" só aparece se o lint gerou `metrics`; página sem dado nunca é marcada como em dia por omissão.

## 4. Decisões de design

### 4.1 Tipografia

- **Fonte do sistema**, sem arquivo de fonte e sem CDN: `font-family: system-ui, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif` e mono `ui-monospace, "Cascadia Code", Consolas, Menlo, monospace`. Remover o `<link>` do Google Fonts (A3). Alternativa se Felipe quiser a identidade IBM Plex: `@fontsource/ibm-plex-sans` e `@fontsource/ibm-plex-mono` (empacotadas localmente, ainda sem rede).
- Escala: 12 / 13 / 14 / 16 / 20 / 24 / 30 px. **Mínimo 12px**, nada de 9–11px. Corpo da wiki 16px/1.65; interface 14px; `h1` 30, `h2` 24, `h3` 20, `h4` 16 em negrito.
- Largura de leitura `max-width: 72ch`. Textos e títulos com `text-wrap: pretty` / `balance`. Reticências com o caractere `…`.
- Números em tabelas e contadores com `font-variant-numeric: tabular-nums`.
- Ids técnicos (`svc:x`) em mono; **nome legível sempre vem primeiro**. Sem `word-break: break-all`: usar `overflow-wrap: anywhere` só em caminhos e ids longos.
- Rótulos de seção em caixa normal com peso 600 (acabam as 11px em caixa alta).

### 4.2 Espaçamento, forma e cor

- Espaçamento em múltiplos de 4: 4, 8, 12, 16, 24, 32, 48. Raio 6 (controles) e 10 (cartões). Sem sombras pesadas; borda de 1px `--line`.
- Tokens semânticos em `:root` (e uma versão `[data-theme=dark]` / `prefers-color-scheme: dark`): `--bg`, `--surface`, `--surface-2`, `--ink`, `--ink-muted`, `--line`, `--accent`, `--accent-ink`, `--focus`, `--ok`, `--warn`, `--danger`, `--info`, mais uma cor por tipo de nó (`--node-service`…). **Nenhum hex fora de `tokens.css`**; `nodeColor()` e o MiniMap leem os tokens.
- Contraste mínimo AA: 4,5:1 para texto, 3:1 para ícone/borda de controle. `--ink-muted` sobe para um cinza mais escuro (ex.: #475569 no tema claro); conferir todos os pares com uma ferramenta antes de fechar.
- `color-scheme: light dark` no `:root` e `<meta name="color-scheme">`. O tema escuro entra na tarefa W9 (não bloqueia o núcleo).
- Gravidade do selo: ícone diferente por nível (⚠ atenção, ◔ revisar, ✓ ok, ? sem checagem), além da cor.

### 4.3 Estados

| Situação | Comportamento |
|---|---|
| Carregando página | Esqueleto com a forma do conteúdo (título, 2 linhas, tabela); troca para o texto sem salto. `aria-busy="true"` na região |
| Carregando app | Tela de abertura "Carregando o corpus…" com `role="status"`; passa de 800 ms mostra a etapa (grafo, páginas) |
| Erro de rede ou 5xx | `role="alert"`, texto "Não consegui carregar X" + causa curta + botão "Tentar de novo" + comando para o caso do grafo (`build_graph.py --context <raiz>`) |
| Página não existe (404) | "Esta página não existe neste corpus. Pode ter sido renomeada." + botão "Buscar por “<último trecho>”" |
| Doc sem frontmatter | Renderiza normalmente, título do primeiro `# `, selo cinza "Sem metadados" |
| Busca sem termo / sem resultado | Ver §3.2 |
| Lint ausente | Ver §3.4 |
| Grafo vazio com filtros | "Nenhum nó com estes filtros" + botão "Restaurar filtros" |
| Link relativo para arquivo que não está no corpus | Texto com sublinhado tracejado e `title="Link quebrado: <alvo>"` (não vira `<a>` morto) |
| Wikilink que não resolve | Mesmo tratamento do link quebrado |
| Link externo (`http/https`) | `<a target="_blank" rel="noreferrer noopener">` com ícone ↗ e texto "(abre em nova aba)" para leitor de tela |

### 4.4 Teclado e acessibilidade

- Pular para conteúdo, `<main>`, um `h1` por tela, hierarquia sem pular nível.
- Foco visível em todo controle: `:focus-visible { outline: 2px solid var(--focus); outline-offset: 2px }`; nunca `outline: none` sem substituto.
- Árvore da wiki segue o padrão APG de **tree view**: `role="tree"/"treeitem"`, `aria-expanded`, `aria-selected`, tabindex "roving", setas para navegar, `→`/`←` abrir/fechar, `Home`/`End`, digitar a primeira letra pula. Filtro da árvore é um campo à parte (`type=search`, `aria-controls` na árvore).
- Chips de filtro: `<button aria-pressed>`. Selects: `<label>` real. Ajuda em texto visível ou `aria-describedby`, não só `title`.
- Atalhos: `/` ou `Ctrl+K` busca; `Esc` limpa o campo ou fecha o painel; sem atalhos de uma letra que colidam com leitor de tela.
- Contagens e resultados em `aria-live="polite"`. Erros em `role="alert"`.
- Movimento: `@media (prefers-reduced-motion: reduce)` desliga a animação das arestas (`animated: false`) e o `duration` do `fitView` (0).
- Alvo de toque ≥ 44px em `(pointer: coarse)`, ≥ 32px no mouse.
- Grafo: a tela é visual por natureza; o mínimo de acessibilidade é (a) tudo que a barra e o painel fazem funciona por teclado, (b) seleção de nó por lista ("Destacar"), (c) canvas com `aria-label`. Não prometemos navegação nó a nó dentro do canvas.

### 4.5 Responsivo mínimo

| Largura | Wiki | Grafo | Busca / Saúde |
|---|---|---|---|
| ≥ 1100px | 3 colunas: árvore 280 · conteúdo · lateral 280 (TOC + relações) | Canvas + painel 360 | Conteúdo centrado, 960 máx |
| 768–1099px | Árvore vira gaveta ("Índice" no topo, `aria-expanded`); TOC e relações em `<details>` abaixo do título | Painel vira folha inferior (45vh) | Igual |
| 320–767px | Coluna única; cabeçalho com navegação em linha rolável; tabelas rolam no bloco | Canvas em tela cheia, ficha em folha inferior, aviso curto "Melhor em tela maior"; filtros dentro de um botão "Filtros" | Tabela da Saúde vira lista de cartões |

Meta: sem rolagem horizontal da **página** em 320px (só dentro de tabelas e blocos de código), `viewport` com `viewport-fit=cover` e margens `env(safe-area-inset-*)` nas folhas inferiores.

### 4.6 Desempenho

- `/knowledge/docs` e o grafo (nós + arestas, ~200 KB) carregam uma vez e ficam em memória; lint só ao entrar na Saúde ou ao abrir uma página de análise (um fetch, cache de sessão).
- Páginas grandes: medir primeiro. Se a análise de 108 KB passar de 1 s para mostrar o título, dividir o corpo por `h2` em seções com `content-visibility: auto`. Sem virtualização de lista na v2 (337 itens em árvore recolhida e resultados de busca com limite de 50 não pedem).
- Rotas carregadas sob demanda (`React.lazy`): o canvas e o `elkjs` só entram em `/graph`. O app abre na wiki sem baixar o grafo pesado.

## 5. Dependências novas

Só pacotes npm comuns, tudo roda no navegador local, nada chama serviço externo. Versões a confirmar na hora de instalar (verificar na documentação oficial de cada um).

| Pacote | Para quê | Por que não fazer na mão |
|---|---|---|
| `react-markdown` | Transformar markdown em elementos React sem `dangerouslySetInnerHTML`. HTML cru dentro do markdown **não** é renderizado (segurança: docs vêm de repos) | Renderer próprio exigiria parser CommonMark completo |
| `remark-gfm` | Tabelas, listas de tarefas, tachado, autolink (182 docs têm tabela) | Tabela GFM é a parte mais cara de escrever |
| `rehype-slug` | `id` em cada título, base de âncoras e do TOC | 1 arquivo, evita reimplementar a regra de slug |
| `react-router` (v7) | Rotas, `<Link>`, `useSearchParams` para estado na URL, `NavLink` com `aria-current` | Roteador próprio vira fonte de bugs de Voltar/Avançar |

Código próprio (sem dependência): plugin remark de wikilinks `[[id]]` (~30 linhas), extração do TOC (percorre os mesmos nós), resolução de links relativos, tokens CSS.

Fora da v2, de propósito: realce de sintaxe (`rehype-highlight`/`shiki`; os blocos aparecem em mono sem cor), virtualização (`@tanstack/react-virtual`; só se a medição da W2 pedir), biblioteca de componentes, CSS-in-JS, biblioteca de busca no cliente (a busca é do servidor), mermaid (nenhum doc usa), ferramenta de teste de acessibilidade como dependência (usar o Lighthouse do navegador e checklist manual).

Dev: `@testing-library/react` + `jsdom` para os testes de componente da wiki (os testes atuais rodam em `environment: 'node'`; a mudança fica restrita a arquivos `*.test.tsx` com `// @vitest-environment jsdom`).

## 6. Contratos do servidor assumidos

O servidor está sendo feito em paralelo. Este é o formato que a UI usa; qualquer diferença pede ajuste de um lado só (o adaptador em `src/data/`).

- `GET /knowledge/docs` → `{ "docs": [ { path, id?, type?, domain?, label?, title, status?, confidence?, updated?, tags?, aliases?, bytes } ] }`
  - `path` relativo à raiz do contexto, como em `/knowledge/doc?source=` (`docs/…/x.md`).
  - `title` obrigatório: `label` do frontmatter ou o primeiro `# ` (29 docs não têm frontmatter).
  - `bytes` serve para a UI avisar de página grande.
- `GET /knowledge/search?q=&type=a,b&domain=x&limit=50` → `{ "query", "total", "results": [ { path, id?, label, type?, domain?, score, snippet: { text, ranges: [[inicio,fim],…] }, anchor? } ] }`
  - Trecho em **texto puro com intervalos** de destaque, nunca HTML.
  - `anchor` (slug do título) é opcional; o índice `graph/search-index.json` já tem chunks, vale reaproveitar.
  - `q` vazio → 400; sem resultado → 200 com `results: []`.
- `GET /knowledge/lint` → conteúdo de `graph/lint.json` (formato do `lint_knowledge.py --write`). Sem arquivo → **404** (a UI trata como "lint não rodou", não como erro).
- `GET /knowledge/doc?source=` continua como está (só `docs/**/*.md`).

## 7. Tarefas em ordem de entrega

Convenção: cada tarefa termina com um critério que se confere olhando a tela ou rodando um comando. `S1`..`S3` são do servidor (já em curso). Testes: `npm run test` no pacote do viewer deve continuar verde em todas as tarefas.

### Parte A: núcleo da wiki

**W0. Casca, rotas e tokens** (sem mudar o grafo)
- Instalar `react-router`; criar `AppShell` (cabeçalho, navegação, pular conteúdo, `<main>`), rotas da §2.1 com placeholders; mover a tela atual para `/graph` sem mudar o comportamento; criar `tokens.css` com as variáveis da §4.2; remover o `<link>` do Google Fonts e usar a pilha do sistema; `:focus-visible` global.
- Pronto quando: (1) abrir `http://localhost:5177/` vai para `/wiki`; (2) `/graph` mostra o mesmo grafo de hoje, com Focus por duplo clique funcionando; (3) `rg "fonts.googleapis|fonts.gstatic" packages/viewer` não acha nada; (4) com a aba Network aberta, nenhuma requisição sai para outro host; (5) Tab percorre navegação e mostra o contorno de foco em cada item; (6) `document.title` muda por rota.

**W1. Camada de dados da wiki** (depende de S1)
- `src/data/docs.ts`: carregar `/knowledge/docs`; índices `porPath`, `porId`; função `grupoDoDoc(doc)` (tipo → rótulo PT; sem tipo → pasta de origem; "Sem tipo" restante); `slugParaPath`/`pathParaSlug`; resolvedor de links relativos (`resolverLink(origem, alvo)`) e de wikilinks (`[[id]]`, `[[tipo:id]]`, `[[slug]]`).
- Pronto quando: testes unitários passam cobrindo: link `../apis/x.md` relativo a um serviço; link com `#âncora`; link para fora de `docs/`; link para arquivo inexistente; wikilink por id completo; wikilink só com slug; wikilink sem match; doc sem frontmatter cai em "Sem tipo" ou na pasta; e a soma dos grupos da árvore é igual ao total de `/knowledge/docs`.

**W2. Renderizador de markdown**
- Componente `MarkdownView` com `react-markdown` + `remark-gfm` + `rehype-slug`; componentes próprios para `a`, `table` (envolve em `div` com rolagem), `pre/code`, `h1..h4`; plugin de wikilinks; extração do TOC (`h2`/`h3`).
- Pronto quando: abrir `/wiki/architecture/services/alerts-webhook` mostra a tabela de hosts como `<table>` com cabeçalho; `<a>` internos navegam sem recarregar a página; link quebrado aparece tracejado e sem `<a>`; um doc com `<script>` ou `<img onerror>` no texto de teste não executa nada (teste automático); a análise de 108 KB (`fe-react-corp-charter-busing-shopping`) mostra o título em menos de 1 s no painel Performance do Chrome (registrar o tempo no PR); se passar, aplicar a divisão por `h2`.

**W3. Navegação da wiki: árvore + página**
- Árvore por tipo (e alternância por domínio) com filtro local de nomes; página com migalhas, `h1`, selos de tipo/domínio/confiança/atualização, TOC lateral com item atual, estado 404 e esqueleto de carregamento.
- Pronto quando: a árvore mostra, em cada grupo, o mesmo total que a contagem de `type:` do frontmatter em `/knowledge/docs` (ex.: Serviços = 62 e Sistemas externos = 59 no corpus de exemplo; cada grupo igual à contagem de `type:` do frontmatter); setas, `→`, `←`, `Home`, `End` e Enter funcionam na árvore sem mouse; recarregar a URL de uma página abre a mesma página com o grupo dela expandido e selecionado; `/wiki/nao/existe` mostra a mensagem 404 com botão de busca; a página tem exatamente um `h1`.

**W4. Relações e "Ver no grafo"** (depende de W1 e do grafo carregado)
- Bloco de relações da §3.1 a partir de `nodes.json` + `edges.json`, ligação doc ↔ nó pelo `id`, botão "Ver no grafo" com as três regras da §2.4.
- Pronto quando: para um serviço com arestas, a contagem de Chama/É chamado por/Contém na tela bate com a contagem de `edges.json` filtrada por esse `id` e pelos tipos da tabela da §3.1 (teste unitário com um mini-grafo fixo); aresta `inferred` mostra a palavra "inferida"; "Ver no grafo" de um `svc:` abre `/graph` já em Focus nesse serviço; de uma `analysis:` abre o nó selecionado sem Focus; doc sem nó tem o botão desabilitado com a explicação lida pelo leitor de tela.

**W5. Busca** (depende de S2)
- Página `/search` e campo global; filtros de tipo e domínio na URL; trecho com `<mark>`; debounce + cancelamento; estados vazio/sem resultado/erro.
- Pronto quando: digitar um termo atualiza `?q=` e a lista em até 1 s; copiar a URL e abrir em outra aba mostra o mesmo resultado; digitar rápido não deixa resposta velha sobrescrever a nova (teste com respostas fora de ordem); termo sem resultado mostra o texto e o botão "Limpar filtros"; `/` foca o campo de qualquer tela; a contagem é anunciada (`aria-live`).

**W6. Frescor e Saúde do corpus** (depende de S3 e do lint)
- Componente `FreshnessBadge` (tabela da §3.4) usado na página, na busca e na árvore; página `/health` com cartões, filtros e tabela; tratamento do 404 do lint.
- Pronto quando: com um `lint.json` de teste contendo um caso de cada código (`stale`, `vanished`, `unknown_commit`, `pending`, `inferred`, `no_stamp`, `broken_links`, em dia, sem checagem) cada selo aparece com o texto da tabela; teste unitário confirma a ordem de gravidade quando há vários códigos; a contagem do menu "Saúde do corpus" é igual ao número de páginas em Atenção; sem `lint.json` a Saúde mostra o comando e nenhuma página recebe "Em dia".

**W7. Acessibilidade e responsivo da wiki**
- Percorrer as rotas `/wiki`, `/wiki/...`, `/search`, `/health` nas larguras 320, 768, 1024 e 1440; ajustar gaveta da árvore, TOC em `<details>`, tabela da Saúde em cartões, alvos de toque.
- Pronto quando: sem rolagem horizontal da página em 320px nas 4 rotas (verificado com `document.documentElement.scrollWidth <= innerWidth`); Lighthouse Accessibility ≥ 95 em cada uma das 4 rotas; percorrer a wiki inteira só com teclado (abrir doc, trocar de doc pela árvore, buscar, voltar) sem armadilha de foco; contraste dos tokens conferido por ferramenta e sem par abaixo de 4,5:1 para texto.

### Parte B: melhorias do grafo

**G1. Estado do grafo na URL**
- Mover `gcpScope`, `selectedTypes`, `flowEdgesOnly`, `includeRuntime`, `selectedId`, `focusServiceId` e o texto de destaque para `useSearchParams` (valores padrão omitidos).
- Pronto quando: entrar em Focus muda a URL para `?focus=<id>`; recarregar a página volta ao mesmo Focus e mesmo nó selecionado; o botão Voltar sai do Focus; testes existentes de `data/` seguem verdes e um teste novo cobre a ida e volta estado ↔ query.

**G2. Barra reorganizada e acessível**
- Quebrar `Toolbar` em grupos rotulados (Escopo, Tipos, Arestas, Destacar); chips com `aria-pressed`; legenda recolhível dos tipos de nó e de aresta; estatísticas no rodapé do canvas; trocar `title=` por texto visível ou `aria-describedby`; lista de resultados do "Destacar" (listbox).
- Pronto quando: o leitor de tela (ou a árvore de acessibilidade do Chrome) mostra o estado de cada chip como "pressionado/não pressionado"; escolher um nó pelo "Destacar" só com teclado seleciona e centraliza o nó; nenhum texto da barra tem menos de 12px; a barra cabe em duas linhas em 1280px.

**G3. Painel do nó sem markdown cru**
- Remover o `<pre className="md-body">` e `loadMarkdown` do painel; mostrar ficha + conexões + botões "Abrir página" e "Entrar no Focus"; selo de frescor; estado vazio genérico (sem exemplo de domínio).
- Pronto quando: `rg "md-body|loadMarkdown" packages/viewer/src/components` não acha nada; "Abrir página" leva à rota da wiki do nó (ou fica desabilitado com explicação para nó sem página); `rg -i "TB001|cerc|depositaria"` em `packages/viewer` não acha nada (portão de código genérico da spec original).

**G4. Estados e movimento do grafo**
- Carregamento e erro com `role="status"`/`role="alert"` e botão "Tentar de novo"; `prefers-reduced-motion` desliga arestas animadas e anima o `fitView` com duração 0; foco visível nos nós.
- Pronto quando: derrubar `/knowledge/graph/nodes.json` (404) mostra a mensagem com o comando e o botão, e o leitor de tela a anuncia; com "reduzir movimento" ligado no sistema, nenhuma aresta fica animada; Tab chega a um nó do canvas e mostra o contorno de foco.

**G5. Tema escuro e cores do grafo por token**
- `nodeColor()`, `Background` e `MiniMap` passam a ler tokens; tema escuro por `prefers-color-scheme`; `color-scheme` no `:root`.
- Pronto quando: `rg "#[0-9a-fA-F]{3,6}" packages/viewer/src --glob '!tokens.css'` não encontra cor fixa; alternando o tema do sistema, wiki, grafo e Saúde trocam sem trecho ilegível (checar contraste dos tipos de nó nos dois temas); `getComputedStyle(document.documentElement).colorScheme` é `light dark`.

### Parte C: polimento (depois do núcleo)

**W9. Extras da wiki**: botão "Copiar link da seção" nos títulos, copiar bloco de código, voltar ao topo, "última leitura" na árvore. Cada um com critério próprio na hora de planejar; **não** fazem parte do aceite da v2.

### Ordem e dependências

```mermaid
flowchart LR
  S1[S1 /knowledge/docs] --> W1
  S2[S2 /knowledge/search] --> W5
  S3[S3 /knowledge/lint] --> W6
  W0 --> W1 --> W2 --> W3 --> W4 --> W5 --> W6 --> W7
  W0 --> G1 --> G2 --> G3 --> G4 --> G5
  W3 --> G3
  W4 --> G3
```

A Parte B pode andar em paralelo com a A depois da W0, exceto G3 (precisa das rotas da wiki, W3, e do selo, W6).

## 8. Decisões que tomei como padrão (mudar é barato)

| Tema | Padrão da spec | Alternativa |
|---|---|---|
| Fonte | Pilha do sistema, sem arquivo | `@fontsource/ibm-plex-*` empacotado |
| Links `http(s)` nos docs | Abrem em nova aba com ícone ↗ | Mostrar como texto sem link ("tudo interno") |
| Agrupamento da árvore | Por tipo, alternável para domínio | Só pasta (espelha o disco) |
| Tema escuro | Entra na G5, depois do núcleo | Fora da v2 |
| Realce de sintaxe | Fora da v2 | `rehype-highlight` na W9 |
| Roteador | `react-router` | Hash simples sem dependência (perde URLs limpas) |

## 9. Riscos e não confirmado

- **Formato exato de `/knowledge/docs` e `/knowledge/search`** vem do servidor em construção; a §6 é o que a UI espera. Pedir ao servidor `title` e `bytes` evita um segundo fetch por página.
- **Contraste**: os valores de `--muted` e do realce são estimados por cálculo mental, não medidos; a W7 tem a checagem por ferramenta.
- **Tamanho do render**: o tempo de 108 KB é hipótese; a W2 mede antes de decidir a divisão por seção.
- **`lint.json` só cobre `analyses/` e links**: páginas de serviço, lib etc. ficam sem selo de frescor (só "links quebrados"). Isso é limite do lint de hoje, não da tela; se Felipe quiser selo para todas, é mudança no `lint_knowledge.py`.
- **Cobertura de wikilinks**: 12 arquivos usam `[[...]]`; a regra de resolução (`id` completo, `tipo:slug`, slug) foi inferida desses exemplos e deve ser confirmada contra o contrato de frontmatter (`contracts/frontmatter.md`) na W1.
- **Tooling**: `react-router` v7 e os pacotes `remark/rehype` mudam de API entre versões; conferir a documentação da versão instalada antes de codar (não foi feito nesta spec, que só descreve comportamento).
- Não foi feita auditoria ao vivo (viewer não foi aberto no navegador); as evidências da §1 vêm da leitura de `App.tsx`, `Toolbar.tsx`, `DetailPanel.tsx`, `GraphCanvas.tsx`, `App.css`, `index.html`, `handleKnowledgeRequest.ts` e do corpus.
