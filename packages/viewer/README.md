# AKP Knowledge Viewer

App local só de leitura: grafo (Cytoscape + fcose), pesquisa em todo o corpus (MiniSearch),
leitura de documentos numa gaveta (react-markdown, sem HTML cru) e tela de saúde com os selos
do lint. Um contexto por processo; nada é buscado fora da máquina.

## Uso

```bash
cd ~/projects/akp
eval "$(fnm env)" && fnm use --install-if-missing 24
AKP_CONTEXT=~/projects/context/<nome> npm run viewer
```

O contexto vem da variável `AKP_CONTEXT`. A opção `--context` não funciona com o Vite 7
(ele recusa opções que não conhece), então use a variável.

Abre http://localhost:5177

## Dados que o viewer lê (gerados no contexto)

| Arquivo | Comando | Sem ele |
|---|---|---|
| `graph/{nodes,edges,metadata}.json` | `python3 skills/akp-knowledge/scripts/build_graph.py --context <raiz>` | o app não abre |
| `graph/search-index.json` | `python3 skills/akp-knowledge/scripts/build_search_index.py --context <raiz>` | a pesquisa mostra o comando |
| `graph/lint.json` | `python3 skills/akp-knowledge/scripts/lint_knowledge.py --context <raiz> --write` | sem selos; a Saúde mostra o comando |
| `graph/view.json` | `python3 skills/akp-knowledge/scripts/build_graph.py --context <raiz>` (sai junto do grafo) | a visão Por camada/Por domínio mostra o comando e oferece a visão completa |

## Rotas locais (`/knowledge`, só leitura, nada sai da máquina)

| Rota | Retorna |
|---|---|
| `/knowledge/graph/{nodes,edges,metadata,search-index,lint}.json` | grafo, índice de busca e lint |
| `/knowledge/doc?source=docs/...md` | markdown de uma página |

## Endereços

O estado fica na URL (Voltar e Avançar funcionam): `?focus=` e `?sel=` (nó), `?types=`, `?gcp=`,
`?flow=1`, `?runtime=`, `?hl=` (filtros), `?doc=` e `?sec=` (leitura), `?q=`, `?tipo=`, `?dominio=`
(pesquisa), `?view=saude` e, na visão geral, `?modo=dominios|completa` (padrão Por camada), `?plat=1`
(mostrar plataforma) e `?lib=` (quem usa a lib).
