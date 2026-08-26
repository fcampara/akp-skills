# AKP Knowledge Viewer

Canvas read-only da Architecture Knowledge Platform — **React Flow (XYFlow) + ElkJS**.
Serve o grafo de um contexto AKP via middleware `/knowledge` (um corpus por processo).

## Pré-requisitos

- Node `>=22` (ver `.nvmrc`; usar `fnm use`)
- Context root resolvido: `--context`, `AKP_CONTEXT`, ou `~/.akp/config.yml`

## Uso

```bash
cd packages/viewer
eval "$(fnm env)" && fnm use
npm install
npm run dev -- --context ~/projects/context/<nome>
# http://localhost:5177
```

Na raiz do engine: `npm run viewer -- --context ~/projects/context/<nome>`.

Build:

```bash
npm run build && npm run preview -- --context ~/projects/context/<nome>
```

O grafo e os markdowns vêm de `GET /knowledge/graph/{nodes,edges,metadata}.json` e
`GET /knowledge/doc?source=` — gerados no contexto, não copiados para este pacote.

## O que faz (MVP)

- Sub Flows por `deploy_platform` + filtro por família de cloud (pattern do corpus) · tipo · busca · minimap · zoom
- Clique → painel com markdown, conexões, stack, **deploy Helm**

## Modo Focus (SDG)

- Clique em um serviço no inventário para abrir seu ego-grafo em faixas: upstream, foco, downstream e runtime.
- Tópicos com `hub: true` (ou `role: egress`) aparecem no fluxo, mas seus consumidores não são expandidos.
- Nós podem ser arrastados apenas durante a sessão Focus; sair ou trocar a âncora recalcula o layout Elk.
- Consulte o design do viewer em `docs/superpowers/specs/2026-08-26-akp-viewer-design.md` para decisões e limites do modo.

## Fonte da verdade

| Dado | Fonte |
| --- | --- |
| Nós / edges | `{context_root}/graph/*.json` via `/knowledge` |
| Texto do painel | markdown do contexto via `/knowledge/doc` |
| Layout canvas | Elk em runtime |

## Fora de escopo (P2)

- Edição no canvas
- Tempo real / multiplayer
- Headroom / search-index: **P4a entregue** (ADR-004 — `retrieve_knowledge.py` + `search-index.json`; Headroom = sessão). Deep-link UI no viewer ainda opcional.
