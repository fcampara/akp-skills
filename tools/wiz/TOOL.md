# Wiz (e scanners de PR como SHIFT)

Scanner de segurança (IaC, imagens, segredos, vulnerabilidades) que reporta no PR como check e/ou comentário. No fluxo AKP é um dos "robôs" que o vigia de PR espera ficar limpos antes da aprovação humana.

## Quem usa

| Papel | Para quê |
|---|---|
| devops (ou `owner`) | lê os apontamentos no PR e manda um lote único ao dev da camada |
| reviewer / revisor-seguranca | confere severidade e decisão de risco antes da aprovação |
| release | confirma robôs limpos antes de merge/deploy |

## Acesso

Sem token próprio no AKP: os resultados chegam como check-run/comentário no PR, lidos com a ferramenta `github`:

```bash
python -I {engine_root}/tools/github/scripts/github_ci.py --token-file <cofre>/GH_TOKEN status --repo <org/repo> --pr N   # linha do check wiz/shift
python -I {engine_root}/tools/github/scripts/github_ci.py --token-file <cofre>/GH_TOKEN comments --repo <org/repo> --pr N --grep "wiz|shift"
```

O vigia (`github/scripts/pr_watch.py --robots wiz,shift`) já espera esses checks. Se o contexto passar a ter API própria do Wiz, acrescentar script aqui.

## Triagem dos apontamentos

| Situação | Ação |
|---|---|
| dentro do escopo do PR | dev corrige direto (um lote só) |
| cosmético / informativo | só listado no PR |
| severidade alta/major com risco aceito | decisão do humano de `risk_acceptance`; registrar em `register_in` |
| falso positivo | justificar no PR |
| fora do escopo do PR | sinalizar, não corrigir |

## Travas

- Só leitura: nunca desligar regra, política ou check.
- Risco aceito só com decisão humana registrada.
- PR só vai à aprovação humana com os robôs limpos (ou risco aceito registrado).

## Campos do contexto (`tools_config.wiz`)

| Campo | O que é |
|---|---|
| `check_names` | nomes dos checks no PR |
| `owner` | papel que recebe e distribui o lote |
| `risk_acceptance` | humano que aceita risco |
| `register_in` | onde o risco aceito fica registrado |
