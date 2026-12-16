# GCP (gcloud e kubectl, somente leitura)

Consulta de recursos na nuvem (projetos, GKE, logs, armazenamento). No fluxo AKP só o papel `owner` do contexto (ex.: release) acessa. Leitura é livre; mudança precisa do OK do Felipe por ambiente.

## Acesso

- `gcloud` e `kubectl` já autenticados na conta do contexto (`account`). Rodar onde estão instalados (no Windows, via `wsl.exe -d Ubuntu -- bash -lc '...'`).
- Se `vpn_required`, ligar antes a VPN (ferramenta `vpn`) e desligar ao terminar.
- Sempre `--project` (gcloud) e `--context` (kubectl) explícitos. O projeto padrão do gcloud não é o do produto.

```bash
python -I {engine_root}/tools/gcp/scripts/gcp_ro.py gcloud --project <projeto> logging read '<filtro>' --limit 50
python -I {engine_root}/tools/gcp/scripts/gcp_ro.py kubectl --context <ctx> -n <ns> get pods
```

O script `gcp_ro.py` recusa (exit 2) qualquer coisa que não seja leitura conhecida e nunca lê valor de segredo.

## Processo

1. Escolher o ambiente em `projects`/`gke` do contexto (stg, int, prd).
2. Se `vpn_required`: `vpn up`, conferir Active.
3. Consultar com `gcp_ro.py`.
4. Terminar: `vpn down`, conferir Inactive.
5. Mudança de recurso (deploy, escala, reinício, apagar): não faz sozinho; pede OK do Felipe por ambiente. Permissão (IAM): só por IaC.

## Travas

- Leitura livre; escrita só com OK explícito do Felipe, por ambiente.
- IAM nunca direto na nuvem.
- Valor de segredo nunca lido nem impresso.
- Sem VPN quando exigida: reportar, não contornar.

## Campos do contexto (`tools_config.gcp`)

| Campo | O que é |
|---|---|
| `account` | conta gcloud |
| `projects` | ambiente -> projeto |
| `gke` | ambiente -> context e namespace |
| `vpn_required` | cluster só responde com VPN |
| `owner` | papel que acessa |
