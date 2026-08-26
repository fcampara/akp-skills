# CERC Knowledge Viewer (P2)

Canvas read-only da Architecture Knowledge Platform — **React Flow (XYFlow) + ElkJS**.

## Pré-requisitos

- Node `>=22` (ver `.nvmrc`)
- Grafo gerado: `python3 ~/projects/context/cerc/docs/tools/build_graph.py`

## Uso

```bash
# comentar .nvmrc se a regra do time exigir — aqui usamos fnm use
cd ~/projects/context/cerc/viewer
eval "$(fnm env)" && fnm use
npm install
npm run sync-graph   # copia graph/*.json → src/data/generated/
npm run dev          # http://localhost:5177
```

Build:

```bash
npm run build && npm run preview
```

## O que faz (MVP)

- Sub Flows (grupos TIO vs Book) + filtro por tipo · busca · minimap · zoom
- Clique → painel com markdown, conexões, stack, **deploy Helm**

## Modo Focus (SDG)

- Clique em um serviço no inventário para abrir seu ego-grafo em faixas: upstream, foco, downstream e runtime.
- O tópico `async-output` é tratado como hub/sink: aparece no fluxo, mas seus consumidores não são expandidos.
- Nós podem ser arrastados apenas durante a sessão Focus; sair ou trocar a âncora recalcula o layout Elk.
- Consulte o [design do Service Dependency Graph](../docs/superpowers/specs/2026-07-29-viewer-service-dependency-graph-design.md) para decisões e limites do modo.

## Fonte da verdade

| Dado | Fonte |
| --- | --- |
| Nós / edges | `../graph/` (derivado) |
| Texto do painel | `../docs/**/*.md` |
| Layout canvas | Elk em runtime (layouts JSON do graph são opcionais/futuros) |

Regenerar grafo após mudar docs:

```bash
python3 ~/projects/context/cerc/docs/tools/build_graph.py
npm run sync-graph
```

## Fora de escopo (P2)

- Edição no canvas
- Tempo real / multiplayer
- Headroom / search-index: **P4a entregue** (ADR-004 — `retrieve_knowledge.py` + `search-index.json`; Headroom = sessão). Deep-link UI no viewer ainda opcional.
