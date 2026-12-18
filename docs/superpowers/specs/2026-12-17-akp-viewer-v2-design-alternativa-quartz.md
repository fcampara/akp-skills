> **[DESCARTADA] Alternativa com wiki Quartz.** Depois desta versão o Felipe decidiu não usar wiki separada: pesquisa e leitura ficam dentro do viewer. Vigente: `2026-12-17-akp-viewer-v2-design.md`. Mantida só como registro do teste do Quartz (§1 e §2) e para o caso de querer navegação por pastas e site público depois.

# AKP Viewer v2: wiki com ferramenta de mercado + grafo atual

Data: 2026-12-17 · Status: proposta para aprovação · Escopo: `packages/viewer` e uma pasta nova para a wiki
Substitui a primeira versão desta spec (wiki própria em React), arquivada em `2026-12-17-akp-viewer-v2-design-alternativa-wiki-propria.md`.
Spec base do grafo: `2026-08-26-akp-viewer-design.md` (continua valendo onde não for citado aqui).
Nenhum arquivo do viewer ou do corpus foi alterado ao escrever esta spec.

## 0. Decisão em uma frase

**Não construir a wiki.** Usar o **Quartz** (gerador de wiki a partir de pastas de markdown, feito para cofres do Obsidian) como wiki, manter o viewer de grafo que já existe (Focus, hubs, `owns` de facade) e escrever só um pré-processador pequeno que alimenta o Quartz com o que ele não sabe: as relações do `edges.json` e o frescor do `lint.json`.

**Revisão (mesmo dia, pedido do Felipe):** o **desenho** do grafo também passa para uma biblioteca de mercado, o **Cytoscape.js** (MIT), no lugar de React Flow + ELK. Cada nó mostra só o nome e a cor do tipo (banco, API, serviço, tópico...). As regras de Focus, hubs, `owns` e filtros continuam em `src/data`, que não muda. Cada nó se liga à sua página da wiki e o painel do grafo carrega as informações dela (§4.2).

Critérios do Felipe: (1) boa para trabalhar com IA, (2) muito usada no mercado, (3) reconhecida, (4) nada recriado do zero.

## 1. Comparação das ferramentas

Dados medidos em 2026-12-17 (GitHub API e registros npm/PyPI, consulta pública).

| Ferramenta | Estrelas | Uso medido | Backlinks | Grafo | Busca local | Wikilinks `[[ ]]` | Serve o corpus sem recriar? |
|---|---|---|---|---|---|---|---|
| **Quartz** v5.5 (MIT) | 13,7 mil | ativo (último push 15/12) | ✓ nativo | ✓ local e global | ✓ texto completo | ✓ | ✓ **testado** (§2) |
| Obsidian (app fechado) | 24 mil no repositório de releases | referência do mercado para cofres de markdown | ✓ | ✓ | ✓ | ✓ | ✓ abre a pasta, mas é app por pessoa, sem site e sem as relações do `edges.json` |
| MkDocs Material (MIT) | 27,7 mil | 3,75 mi de downloads/semana (PyPI) | — (plugin de terceiros) | — | ✓ | — (plugin de terceiros) | Não: faltam backlinks e grafo, teríamos de criar |
| Docusaurus (Meta, MIT) | 66,9 mil | 2,2 mi/semana (npm `@docusaurus/core`) | — | — | só com plugin | — | Não: é site de documentação, não wiki; MDX é rígido com `<` e `{` dos nossos docs |
| Backstage (CNCF) | 35 mil | 286 mil/semana (npm) | catálogo com relações | catálogo | ✓ | — | Possível, mas é um portal inteiro (autenticação, catálogo em YAML por entidade); projeto grande à parte |
| Starlight / VitePress | 9,8 mil / 18,6 mil | 3 mi / 2 mi por semana | — | — | ✓ | — | Não: documentação de produto, sem modelo de wiki |

Leitura por critério:

- **Trabalhar com IA:** em todas as opções o conteúdo continua markdown em git, que o agente lê e edita sem formato proprietário. Isso é o que importa de verdade e o Quartz mantém: ele só lê as pastas, nunca grava no corpus. Extra do Quartz: gera `contentIndex.json` (2 MB, texto de todas as páginas) que um agente pode consultar. Não verifiquei suporte a `llms.txt` nem a MCP em nenhuma delas.
- **Uso no mercado e reconhecimento:** o Quartz é menor que MkDocs Material, Docusaurus e Backstage, e isso é um ponto fraco real. Em compensação é o publicador padrão do ecossistema Obsidian, e o Obsidian é a ferramenta mais conhecida para cofres de markdown. O mesmo corpus abre no Obsidian sem mudança (mesmos `[[wikilinks]]`, mesmo frontmatter), então quem preferir o app tem o caminho aberto.
- **Atender a necessidade:** só o Quartz traz de fábrica as quatro coisas que o Felipe pediu (navegar por todos os docs, páginas com links clicáveis, relações/backlinks, busca única). Nas outras, ao menos duas dessas viram trabalho nosso.

Se o Felipe preferir reconhecimento acima de encaixe, a segunda opção é **MkDocs Material**: ganha em popularidade, perde backlinks e grafo (que teríamos de gerar por plugin ou script). Esta spec segue com o Quartz.

## 2. Protótipo que prova o encaixe

Feito em pasta descartável do agente (`proto-wiki/`), com uma **cópia** do corpus, sem tocar o repositório do viewer nem o corpus.

| Verificação | Resultado |
|---|---|
| Quartz 5.5.0 (commit `edecfb5`), Node 24 | instala com `npm ci`; plugins vêm de pacotes npm `@quartz-community/*` |
| Build do corpus (338 `.md`) | **8 s**, 1.123 arquivos emitidos, site de 21 MB |
| Página de serviço no navegador | árvore (explorer) por pasta, migalhas, caixa Properties com tags e aliases do frontmatter, data, tempo de leitura, sumário (TOC), visão de grafo local, busca, modo escuro e modo leitor |
| Busca por "consul" (Ctrl+K) | 8 resultados (`consul-kv`, `consul`, `migrate-host-consul`…) |
| Links quebrados | o build lista sozinho: 8 links em 3 páginas (ex.: análise de `fe-digital-insurance` aponta para `fe-digital-insurance/claude` e para dois arquivos de `architecture/cases/` que não existem) |
| Chamadas externas | a configuração **padrão** do Quartz usa serviços externos (Google Fonts, analytics Plausible, KaTeX no CDN, links do rodapé). Com a configuração da §4 sumiram: busca por `src`/`href` externos no HTML gerado só acha o link "Criado com Quartz" do rodapé (um link, não carrega nada) |
| Corpus | **1 arquivo com frontmatter inválido** derruba o build do Quartz: `architecture/guides/voacvc-npm-setup.md` tem `- @voacvc-packages` sem aspas (em YAML, `@` no início é reservado). Dos 308 arquivos com frontmatter, é o único inválido |

Captura da página de teste: `C:/Users/corpp132460/OpenBot/Agents/agent-7d1ab476-d0ea-4128-b745-f9f414a227ed/browser-screenshots/screenshot-2026-12-17T20-43-58-351Z-4330dc87.png`.

Lacunas que o protótipo mostrou (e a §3 resolve):

1. **Backlinks e grafo só enxergam links escritos.** O corpus cita serviços por id em texto (`svc:shopping-apps-health`), não por link, então `consul-kv` aparece sem nenhum backlink. As relações reais estão no `edges.json` (673 arestas).
2. **Sem selo de frescor.** O Quartz não conhece o `lint.json`.
3. **Árvore por pasta, não por tipo.** A pasta `services/` mistura 62 serviços e 59 sistemas externos.
4. **Sem a lógica do grafo atual** (Focus, hubs, `owns` de facade). Isso fica no viewer.

## 3. Arquitetura

```
 corpus (somente leitura)            graph/edges.json, nodes.json, lint.json
 C:/context/<ctx>/docs/*.md                          │
          │                                          │
          └──────────────► build_wiki_content.py ◄───┘     (novo, só Python, ~200 linhas)
                                   │  escreve uma CÓPIA em .akp/wiki/content/
                                   ▼
                          Quartz (pacote fixado)  ── build 8 s ──►  .akp/wiki/public/
                                   │
        ┌──────────────────────────┴──────────────────────────┐
        ▼                                                     ▼
   /wiki/  (site da wiki, servido pelo mesmo servidor)    /  (viewer do grafo atual)
        └──────────── links "Ver no grafo" ◄──────────────► "Abrir na wiki" ────┘
```

### 3.1 O que o pré-processador faz (única parte nossa)

Entrada: pasta `docs/`, `graph/nodes.json`, `graph/edges.json`, `graph/lint.json` (opcional). Saída: cópia em `.akp/wiki/content/`. **Nunca escreve no corpus.**

| Ação na cópia | Detalhe |
|---|---|
| Seção **Relações** no fim de cada página que é nó do grafo | Listas **Chama**, **É chamado por**, **Contém**, **Pertence a**, **Documentos**, com `[[wikilinks]]` para as páginas. Mapeamento dos 11 tipos de aresta na tabela abaixo. Aresta `inferred` leva a palavra "inferida". Com isso o backlink e o grafo do Quartz passam a refletir o `edges.json` |
| Link **Ver no grafo** | Link markdown comum para o viewer: `/?focus=<id>` se o id é `svc:`, `layout:`, `db:` ou `topic:`; `/?sel=<id>` para os demais. Página sem nó não recebe o link |
| Frescor no frontmatter | Campo `frescor` (texto do selo) e tag `frescor/atencao`, `frescor/revisar` ou `frescor/em-dia`. A caixa Properties do Quartz já mostra o campo e as tags viram páginas de listagem |
| Tags de filtro | `tipo/<type>` e `dominio/<domain>` somadas às tags existentes, para buscar e listar por tipo e domínio |
| Página **Saúde do corpus** (`saude.md`) | Gerada: contagem por gravidade e tabela com página, problema, detalhe e link |
| Id → página | Ligação pelo `id` do frontmatter, não por `node.source` (nós de análise são stubs e apontam para `edges.yaml`) |

Relação por tipo de aresta (fonte: 673 arestas do `edges.json`):

| Grupo | Arestas |
|---|---|
| Chama | saída de `integrates_with`, `uses`, `consumes`, `depends_on`, `publishes`, `reads`, `updates`, `produces`, `processes` |
| É chamado por | entrada dos mesmos tipos |
| Contém | saída de `contains`, `owns` |
| Pertence a | saída de `belongs_to` e entrada de `contains`, `owns` |
| Documentos | `documents` nos dois sentidos |
| Relacionadas | `references`, `supersedes` |

Selos de frescor (códigos do `lint_knowledge.py`):

| Selo | Código do lint | Gravidade |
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

Quem não está no `lint.json` fica sem selo (o lint de hoje cobre só `analyses/` e links). Nunca se marca "em dia" por falta de dado.

### 3.2 Servir tudo num só lugar

- O servidor do viewer (`knowledgePlugin`) passa a servir também a pasta `.akp/wiki/public/` sob **`/wiki/`**. O Quartz suporta `baseUrl` com subcaminho; um comando, uma porta (5177), duas áreas: **Grafo** em `/` e **Wiki** em `/wiki/`.
- Cabeçalho do viewer ganha dois links: "Wiki" e "Grafo". Na wiki, o link "Grafo" entra pelo rodapé/cabeçalho do Quartz por configuração (sem plugin novo); o link por página já vem do pré-processador.
- Comando: `npm run wiki -- --context <raiz>` roda pré-processador + build do Quartz; `npm run viewer` serve os dois. Em desenvolvimento, `npx quartz build --serve` do próprio Quartz atualiza ao salvar.
- Onde o Quartz mora: pacote **fixado em versão** (tag/commit), baixado para um cache fora do repositório (`~/.akp/wiki-engine/`) pelo comando acima. Não copiar o código do Quartz para dentro do repositório do AKP.

### 3.3 Configuração interna do Quartz (já validada no protótipo)

Mudanças em relação ao padrão, todas para "nada externo":

| Chave | Padrão do Quartz | Nossa |
|---|---|---|
| `analytics` | `plausible` | `null` |
| `theme.fontOrigin` / `cdnCaching` | `googleFonts` / `true` | `local` / `false` |
| fontes | Schibsted Grotesk, Source Sans Pro, IBM Plex Mono | `system-ui` e `ui-monospace` |
| plugin `latex` | ligado (carrega KaTeX do CDN) | desligado |
| plugins `og-image`, `cname`, `comments`, `encrypted-pages`, `canvas-page` | ligados ou sem uso | desligados |
| rodapé | links do projeto Quartz | vazio |
| `locale` | `en-US` | `pt-BR` |
| `markdownLinkResolution` | `shortest` | `relative` (o corpus usa `](../x.md)`) |
| `enableRSS` | `true` | `false` |

## 4. Auditoria do viewer atual (parte do grafo)

Só os itens que continuam valendo, já que a leitura de markdown sai do viewer. `FUE` = skill `frontend-ui-engineering`; `WDG` = `web-design-guidelines`.

| # | Problema | Onde | Regra violada |
|---|---|---|---|
| A1 | Markdown cru em `<pre>` no painel. Some com a wiki: o painel passa a ter só a ficha e o botão "Abrir na wiki" | `DetailPanel.tsx:478`, `App.css:341` | FUE HTML semântico; WDG Typography |
| A2 | Sem URL: escopo, tipos, arestas, busca, nó e Focus só em `useState`. Link e recarga perdem tudo; sem isso, "Ver no grafo" não consegue abrir um nó | `App.tsx:56-62` | FUE escada de estado; WDG Navigation & State |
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

### 4.1 Decisões de design do que fica no viewer

- Fonte do sistema, escala mínima 12px, espaçamento em múltiplos de 4, tokens semânticos de cor (nenhum hex fora do arquivo de tokens), `:focus-visible` com contorno de 2px, contraste AA (4,5:1 texto; conferir `--muted` sobre `--bg` com ferramenta, está perto de 4,4:1 por conta estimada).
- Estados: carregamento e erro com `role="status"`/`role="alert"` e botão "Tentar de novo"; painel vazio com texto genérico ("Selecione um nó para ver a ficha. Duplo clique em serviço, tópico ou banco abre o Focus.").
- Teclado: lista de resultados do campo "Destacar" (setas e Enter) como alternativa ao clique no canvas; chips com `aria-pressed`.
- Responsivo mínimo: ≥ 1100px canvas + painel de 360; abaixo de 900px, painel vira folha inferior de 45vh; abaixo de 768px, filtros dentro de um botão "Filtros".
- O Quartz traz o próprio tema claro/escuro, responsivo e foco visível; não precisa de trabalho nosso.

### 4.2 Grafo v2: nome + cor, ligado à wiki (protótipo feito no corpus real)

Protótipo descartável (`proto-cy/` na pasta do agente, fora do repositório): 229 nós e 584 relações, desenhados com Cytoscape.js + layout `fcose`, fonte do sistema, sem rede externa.

- **Nó:** círculo com a cor do tipo; tamanho cresce com o número de relações (hub se destaca sem rótulo extra). **Só o nome** como rótulo. Na visão geral só hubs e o que está sob o mouse mostram o nome; ao dar zoom os demais aparecem (limite de fonte mínima).
- **Cores por tipo** (paleta de contraste sobre fundo escuro, sempre com o nome do tipo na legenda, nunca só a cor): serviço azul, API laranja, banco verde, tópico rosa, sistema externo vermelho, biblioteca azul-claro, conceito amarelo, domínio roxo. A cor fica nos tokens (A9).
- **Relações:** linha neutra e fina; ao selecionar um nó, ele e os vizinhos ficam em destaque (o resto some quase por completo), e as setas com a direção aparecem só nas relações do selecionado. Tipo de relação (`uses`, `owns`...) aparece no painel, não no desenho.
- **Fora do desenho:** nós `analysis` e `document` (são páginas da wiki, não componentes) e arestas `documents`. Ficam acessíveis pelo botão "Abrir na wiki".
- **Legenda = filtro:** cada tipo é um botão (`aria-pressed`) com a contagem; liga e desliga o tipo.
- **Painel do nó:** nome, tipo, nº de relações; bloco **Da wiki** com o resumo da página (primeiros parágrafos); botões "Ver página completa" (a página do Quartz dentro do painel) e "Abrir na wiki"; lista de relações com a direção.
- **Como o nó acha a página:** pelo `id` do frontmatter. No corpus de exemplo, **221 de 229** nós visíveis têm página (os 8 sem página são 7 domínios e 1 sistema externo; o painel mostra "Sem página na wiki para este nó" e o botão fica desabilitado).
- **De onde vêm os dados do painel:** o próprio Quartz já publica `static/contentIndex.json` (título, tags, texto de cada página; 2 MB no corpus de exemplo). O pré-processador publica ao lado um `wiki-map.json` (`id do nó` para `caminho da página`). O viewer lê os dois do mesmo servidor, sem endpoint novo.

## 5. Dependências

| Item | Para quê | Observação |
|---|---|---|
| **Quartz 5.x** (MIT), fixado em versão, em cache fora do repositório | Wiki: páginas, árvore, busca, backlinks, grafo local, TOC, modo escuro | Roda local; plugins são pacotes npm `@quartz-community/*`; exige Node ≥ 22.22 (o viewer já exige ≥ 22) |
| Python 3 (já usado pelos scripts do AKP), sem pacote novo se possível | Pré-processador (`build_wiki_content.py`) | Usa o mesmo leitor de frontmatter do `lint_knowledge.py` |

| **Cytoscape.js** + **cytoscape-fcose** (MIT) | Desenho e layout do grafo | Entram no `package.json` do viewer; saem `@xyflow/react` e `elkjs` quando a G5 estiver pronta. Bundle de teste: 1,3 MB sem compressão |

Nada novo no `package.json` do viewer para a wiki. Para a Parte B (grafo) a única dependência opcional é `react-router`; dá para fazer o estado na URL com `URLSearchParams` e `history.pushState` sem nenhuma (ver G1).

## 6. Tarefas em ordem de entrega

Convenção: cada tarefa termina com algo que se confere olhando a tela ou rodando um comando. `npm run test` do viewer e os testes Python do `akp-knowledge` seguem verdes em todas.

### Parte A: wiki com Quartz

**W1. Corrigir o que quebra o build.**
- Corrigir `architecture/guides/voacvc-npm-setup.md` (aspas em `@voacvc-packages`) e acrescentar ao `lint_knowledge.py` o código `invalid_frontmatter` (arquivo que o parser YAML recusa).
- Pronto quando: o Quartz builda o corpus **sem copiar nem editar nada** (sem o ajuste manual do protótipo) e o lint lista, num corpus de teste com frontmatter quebrado de propósito, o arquivo com o código `invalid_frontmatter`.

**W2. Empacotar o Quartz com a configuração interna.**
- Comando `npm run wiki -- --context <raiz>`: baixa a versão fixada para o cache, instala, gera a cópia e builda em `.akp/wiki/public/`; arquivo de configuração versionado no repositório do AKP com a tabela da §3.3.
- Pronto quando: o comando termina em menos de 60 s no corpus de exemplo e gera as 338 páginas; `grep -rE '(src|href)="https?://' .akp/wiki/public --include=*.html` não acha nada além do link "Criado com Quartz" do rodapé (um link que não carrega nada); `grep -r "fonts.googleapis\|jsdelivr\|plausible" .akp/wiki/public` não acha nada.

**W3. Pré-processador: relações e tags.**
- `build_wiki_content.py` gera a cópia com a seção Relações, o link "Ver no grafo", as tags `tipo/…` e `dominio/…`, e o `wiki-map.json` (`id` do nó para caminho da página, publicado em `/wiki/`).
- Pronto quando: teste com um mini-corpus fixo confere que, para cada nó, as contagens de Chama, É chamado por, Contém, Pertence a e Documentos batem com `edges.json`; no corpus de exemplo, a página `consul-kv` passa a ter pelo menos um backlink no Quartz; `git status` do corpus continua limpo depois da execução; o `wiki-map.json` cobre todo nó que tem documento com o mesmo `id` (no corpus de exemplo, 221 dos 229 nós visíveis) e nenhum caminho do mapa aponta para página que não existe.

**W4. Frescor e Saúde do corpus.**
- O pré-processador lê `lint.json` e injeta `frescor` e tags `frescor/*`; gera `saude.md`.
- Pronto quando: com um `lint.json` de teste que traga um caso de cada código da tabela da §3.1, cada selo aparece na caixa Properties da página com o texto da tabela; a página Saúde lista cada caso uma vez, ordenada por gravidade; sem `lint.json`, a Saúde mostra o comando para gerar e nenhuma página recebe "em dia".

**W5. Servir sob `/wiki/` e ligar com o grafo.**
- O `knowledgePlugin` serve `.akp/wiki/public/` em `/wiki/`; cabeçalho do viewer com links Wiki e Grafo; wiki com link para o grafo.
- Pronto quando: `http://localhost:5177/wiki/` abre a wiki e `http://localhost:5177/` abre o grafo na mesma porta; o link "Ver no grafo" de uma página de serviço abre o grafo já em Focus nesse serviço (depende da G1); `/wiki/` sem build mostra mensagem com o comando em vez de erro em branco.

**W6. Busca por tipo e domínio.**
- Validar no Quartz como filtrar por `tipo/…` e `dominio/…` (busca por tag e páginas de tag). Se a busca do Quartz não combinar texto e tag, usar as páginas de tag como filtro e registrar a limitação.
- Pronto quando: é possível chegar, em até 3 cliques ou digitações, à lista de todas as páginas de um tipo e à de um domínio, e a busca de texto "consul" continua retornando as mesmas páginas de antes.

### Parte B: grafo (viewer atual)

**G1. Estado do grafo na URL.** `gcpScope`, `selectedTypes`, `flowEdgesOnly`, `includeRuntime`, `selectedId`, `focusServiceId` e o texto de destaque vão para a query (`?focus=&sel=&types=&gcp=&flow=&runtime=&hl=`), valores padrão omitidos.
- Pronto quando: entrar em Focus muda a URL para `?focus=<id>`; recarregar volta ao mesmo Focus e nó; o botão Voltar sai do Focus; teste novo cobre a ida e volta estado ↔ query; testes existentes de `src/data` seguem verdes.

**G2. Higiene do grafo.** Remover o `<link>` do Google Fonts (A3); `:focus-visible`; `aria-pressed` nos chips; nada abaixo de 12px; tokens de cor; `prefers-reduced-motion`; `role="status"/"alert"` com "Tentar de novo".
- Pronto quando: `rg "fonts.googleapis|fonts.gstatic" packages/viewer` não acha nada; com a aba Network aberta nenhuma requisição sai do domínio local; Tab mostra contorno de foco em cada controle; a árvore de acessibilidade do Chrome mostra "pressed" nos chips ligados; `rg "#[0-9a-fA-F]{3,6}" packages/viewer/src --glob '!tokens.css'` não acha cor fixa; com "reduzir movimento" ligado no sistema nenhuma aresta fica animada.

**G3. Painel do nó ligado à wiki.** Tirar `<pre className="md-body">` e `loadMarkdown` do painel. Painel novo: ficha, bloco "Da wiki" (resumo vindo de `/wiki/static/contentIndex.json` via `wiki-map.json`), "Ver página completa" (a página do Quartz dentro do painel), "Abrir na wiki", "Entrar no Focus" e lista de relações com direção; estado vazio genérico.
- Pronto quando: `rg "md-body|loadMarkdown" packages/viewer/src/components` não acha nada; clicar em um nó com página mostra o resumo dela em menos de 1 s e "Ver página completa" mostra a página; nó sem página mostra a mensagem e o botão desabilitado; `rg -i "TB001|cerc|depositaria" packages/viewer` não acha nada; sem `/wiki/` publicada, o painel mostra a ficha e uma linha com o comando para gerar, sem erro em branco.

**G4. Barra do grafo organizada** (opcional, depois do resto). Grupos rotulados (Escopo, Tipos, Arestas, Destacar), estatísticas no rodapé do canvas, lista de resultados do "Destacar" por teclado, legenda recolhível.
- Pronto quando: a barra cabe em duas linhas a 1280px; escolher um nó pelo "Destacar" só com teclado seleciona e centraliza o nó.

**G5. Desenho do grafo com Cytoscape.js (nome + cor por tipo).** Trocar `GraphCanvas`/`KnowledgeNode` e `elkLayout` por um canvas Cytoscape, conforme a §4.2. Mantém `applyFocusFilters`, regras de hub e `owns`, e os testes de `src/data`.
- Pronto quando: a visão geral mostra os nós `service`, `api`, `database`, `topic`, `external_system`, `library`, `concept` e `domain` só com nome e cor; cada cor tem legenda com contagem e o botão liga e desliga o tipo (`aria-pressed`); clicar em nó destaca a vizinhança e esmaece o resto; Focus continua abrindo pelo duplo clique e pela URL (G1); os testes de `src/data` seguem verdes; `rg "@xyflow|elkjs" packages/viewer` não acha nada; com 229 nós, o primeiro desenho aparece em menos de 3 s num notebook comum (medir e registrar o valor).

### Ordem

```mermaid
flowchart LR
  W1 --> W2 --> W3 --> W4
  W3 --> W6
  G1 --> W5
  W2 --> W5
  G1 --> G2 --> G5 --> G3 --> G4
  W5 --> G3
  W3 --> G3
```

A Parte B (G1, G2, G5) pode andar em paralelo com W1 a W4. G3 só depois de G5, W3 e W5: precisa do `wiki-map.json` e da rota `/wiki/`.

## 7. O que muda para o servidor em construção

Os endpoints `/knowledge/docs`, `/knowledge/search` e `/knowledge/lint` que o Chefinho está fazendo **deixam de ser necessários**: busca, lista de páginas e frescor ficam no site gerado pelo Quartz e no pré-processador, que lê o `lint.json` direto do disco. O que o servidor precisa fazer é só servir `.akp/wiki/public/` sob `/wiki/` (W5). O `/knowledge/doc` e o `/knowledge/graph/*` atuais continuam, enquanto o painel do grafo precisar deles.

## 8. Decisões que tomei como padrão

| Tema | Padrão | Alternativa |
|---|---|---|
| Ferramenta de wiki | Quartz | MkDocs Material (mais popular, sem backlinks e grafo) |
| Árvore | Por pasta, como o Quartz faz (as pastas do corpus já separam serviços, análises, APIs, bancos, libs, tópicos) | Por tipo: exige reorganizar a cópia por `type` e trocar links relativos por resolução `shortest`; risco de colisão de nomes |
| Onde roda a wiki | Mesma porta do viewer, em `/wiki/` | Segunda porta, sem tocar no `knowledgePlugin` |
| Obsidian | Opcional para quem quiser editar/ler localmente; o corpus abre nele sem mudança | Não adotar |
| Estado do grafo na URL | `URLSearchParams` próprio | `react-router` |

## 9. Riscos e não confirmado

- **Filtro por tipo/domínio na busca do Quartz** não foi testado combinado com texto; a W6 valida antes de prometer.
- **Servir sob `/wiki/` com `baseUrl` de subcaminho** não foi testado (o protótipo rodou na raiz); a W5 valida.
- **Versão do Quartz:** a 5.x trocou o sistema de plugins para pacotes npm; fixar versão e conferir a documentação da versão instalada antes de mexer em configuração.
- **Reconhecimento menor** que o de MkDocs Material, Docusaurus e Backstage (números da §1).
- **O lint só cobre `analyses/` e links**; o selo de frescor só aparece onde o lint chega. É limite do lint, não da wiki.
- **Wikilinks do corpus** (`[[lib:x]]`, `[[guide:id]]`, 12 arquivos): o Quartz resolve por nome de arquivo, não por `tipo:id`; é preciso conferir no build quais deles ficaram sem destino (o pré-processador pode reescrevê-los na cópia para o caminho certo).
- **Cytoscape:** o protótipo roda com dados reais, mas não foi testado com teclado e leitor de tela (canvas não é acessível por si; a lista do "Destacar" em G4 é a alternativa) nem o tempo de primeiro desenho em máquinas lentas. O layout `fcose` posiciona diferente a cada abertura; fixar a semente (`randomize: false` com posições salvas ou semente fixa) se o time quiser mapa estável.
- **Painel com a página inline (`iframe`):** funcionou no protótipo em outra porta; sob `/wiki/` na mesma origem precisa conferir que o servidor não envia `X-Frame-Options` negando. Sem isso, o resumo e o botão "Abrir na wiki" bastam.
- **Segurança:** o site é estático e local; nenhuma chamada externa no HTML/CSS/JS gerado (verificado por busca de texto, não por captura de rede em execução).
- O protótipo e o servidor de teste estão em `proto-wiki/` na pasta do agente Refinamento e podem ser apagados sem efeito no repositório.
