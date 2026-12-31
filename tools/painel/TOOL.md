# painel — job que atualiza o painel do fluxo (sem modelo)

Script: `tools/painel/scripts/atualizar_painel.py` (Python stdlib; reusa `tools/github/scripts/github_ci.py`, só leitura no GitHub).
Quem escreve o quê: ver `flows/painel.md`.

## Uso

```
GH_TOKEN=<do cofre, nunca impresso> python -I atualizar_painel.py --db <agent-data.db> [--repos cerccom/direct,cerccom/direct-iac] [--dry-run]
python -I atualizar_painel.py --db <agent-data.db> --texto     # só lê o banco, imprime o resumo (etapas, PRs, watches)
```

- `--db` ou env `PAINEL_DB`: arquivo SQLite compartilhado do OpenBot. Nesta máquina: `C:\Users\felip\OpenBot\Shared\Data\agent-data.db`.
- Grava `akp_prs` (titulo, base, head, estado, ci, veredito_shift, mergeable) e `akp_watch` só com id `pipe-*` (checks pendentes/falhando de PR aberto; somem quando resolvem). Preserva `card` e `aguardando` já gravados. Não toca `akp_cards`, nem `akp_watch` `vigia-*`.
- PR que já está no painel e fechou/mergeou tem o estado final gravado (`merged`/`fechado`).
- Acesso ao banco: timeout de 10 s, leituras antes, UMA transação curta (`BEGIN IMMEDIATE`) só no fim, depois das chamadas de API. Banco travado → erro 3 sem estragar nada.
- Exit: 0 ok, 2 ok com avisos (repo/PR sem acesso: registrado, não contornado), 3 erro de banco, 1 token/args.
- Rodar com Python do Windows (mesmo sistema de arquivos do OpenBot, travas do SQLite coerentes), não pelo WSL.
