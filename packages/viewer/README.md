# AKP Knowledge Viewer

Canvas read-only (React Flow + Elk). Um contexto por processo.

## Uso

```bash
cd ~/projects/akp
eval "$(fnm env)" && fnm use --install-if-missing 24
# a partir da raiz, workspace:
npm run viewer -- --context ~/projects/context/<nome>
# ou:
export AKP_CONTEXT=~/projects/context/<nome>
npm run viewer
```

Abre http://localhost:5177

Grafo precisa existir: `python3 skills/akp-knowledge/scripts/build_graph.py --context <root>`.
