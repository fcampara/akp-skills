# ArgoCD (deploy GitOps em Kubernetes)

Publica as aplicações no cluster a partir de repos GitOps (app e values por ambiente). No fluxo AKP, entra quando o deploy depende de um app que ainda não existe no ArgoCD, quando o pod não pega a imagem nova, ou quando é preciso publicar um serviço de apoio (mock, stub) num ambiente de teste.

## Quem usa

| Papel | Para quê |
|---|---|
| devops (ou `owner`) | dono: diagnostica sync e saúde, provisiona app (com acesso) ou monta o pedido ao `holder` (sem acesso) |
| release | confere que a imagem do card chegou ao ambiente antes de acionar o QA |

## Acesso

`tools_config.argocd.access`:

| Valor | O que o papel faz |
|---|---|
| `none` | o time não entra no ArgoCD nem nos repos GitOps. Usa só a evidência externa (`evidence`): log da pipeline, imagem e saúde do pod pela ferramenta de observabilidade. App novo, sync forçado ou rollback viram pedido ao `holder`. |
| `read` | lê apps, sync e histórico. |
| `write` | como `read`, mais sync e criação de app nos ambientes permitidos, com ok humano fora de QA/TI. |

## Pedido ao holder (sem acesso)

Um bloco só: nome do app, namespace, ambiente, porta e health, imagem ou repo de código, por que precisa (card) e prazo. Código pronto vai como caminho, não colado.

## Travas

- Sem acesso: não criar repo GitOps à mão nem copiar modelo de outro app.
- Fora de QA/TI: só com ok humano.
- Nunca editar values de produção para destravar teste.

## Campos do contexto (`tools_config.argocd`)

| Campo | O que é |
|---|---|
| `access` | `none`, `read` ou `write` |
| `owner` | papel que responde pela ferramenta |
| `holder` | quem tem o acesso de fato |
| `app_repos`, `deploy_repos` | padrões dos repos que o ArgoCD lê |
| `provisioning` | como nasce um app novo |
| `evidence` | o que dá para observar sem acesso |
