# GitLab

Host dos repositórios, MRs e pipelines de CI. No fluxo AKP é onde a entrega vira branch, MR, pipeline e deploy.

## Quem usa

| Papel | Para quê |
|---|---|
| release | abrir MR (skill `akp-git`), esperar pipeline, conferir branches do card, merge e deploy nos ambientes de teste conforme o gitflow |
| devops | diagnóstico e conserto de pipeline/CI, variáveis de CI, MR de infra |
| tech-lead | ler pipeline e branches dos cards que distribui |

## Acesso

- `git` para clone, branch, commit e push (credencial do próprio git).
- API REST v4 com `GITLAB_TOKEN` (nome da chave no cofre). Caminho do arquivo: ferramenta de cofre do harness (no OpenBot, `list_api_keys`). Nunca o valor no comando.
- Script do pacote, só leitura: `scripts/gitlab_ci.py`. Host por `--host` ou `GITLAB_HOST`.

```bash
python -I {engine_root}/tools/gitlab/scripts/gitlab_ci.py --host <host> --token-file <cofre>/GITLAB_TOKEN \
  status   --project <grupo/repo> (--pipeline ID | --mr IID | --ref BRANCH [--sha SHA])
python -I ... wait     --project <grupo/repo> --mr <iid>        # rodar em segundo plano
python -I ... branches --project <grupo/repo> --key <CHAVE> [--base develop]
```

- `status`: retrato da pipeline; traz o job que falhou e as últimas 40 linhas do log, mascaradas. Exit 0 success, 1 falhou/cancelado, 4 outro status, 3 erro de API.
- `wait`: espera sozinho (polling 45 s, teto 90 min) e imprime o resumo no fim. Exit 0 success ou parada em job manual, 1 falhou, 2 tempo esgotado, 3 erro. Pipeline longa (> ~3 min) nunca se espera no turno: `run_in_background`, um comando por pipeline.
- `branches`: branches e MRs abertos com a chave do card e quantos commits cada branch tem fora da base. Use antes de abrir MR, mandar o card ao release ou acionar o QA, para não deixar correção esquecida fora da secundária.

## Operações comuns

1. Antes de branch, MR, merge ou deploy: ler o gitflow do repo no contexto (`gitflow` do profile ou `standards/gitflow/<repo>.md`). O que está lá vale para aquele repo.
2. Abrir MR pelo template do repo (achar o template antes); alvo = branch-base do gitflow. O host é GitLab: nunca `gh pr create`.
3. Esperar a pipeline com `wait` em segundo plano e ler só o resumo.
4. Pipeline quebrada: `status --pipeline <id>`; abrir o log inteiro só se o resumo não bastar.
5. Pipeline verde não prova deploy: conferir a versão no ar pela ferramenta de saúde/observabilidade do local.

## Travas

- Merge na branch de produção (main ou equivalente): só com aprovação humana explícita para aquela entrega, salvo exceção escrita no gitflow do repo.
- Nunca commit direto em branch-base nem force push em branch de ambiente.
- Merge só depois de confirmação de quem conduz a entrega (gate do fluxo ou ok humano, conforme `policies`).
- MRs fixos do local (`protected_mrs`): nunca fechar nem tirar label. Pode-se pedir redeploy quando o gitflow do local permitir.
- Labels de deploy (`deploy_labels`): só quem o contexto indica, e só uma ativa quando o local exigir.
- Sem acesso a um repo (403/404): bloqueio no tracker; nunca contornar com fork, cópia ou outra conta.
- Sub-agente não faz merge nem deploy; no máximo branch, commit, push e MR, um por repo.
- O script é só leitura. Escrita na API (merge, label, comentário) é ação do agente, com as travas acima.
- Log e JSON grandes: salvar em arquivo e ler só o resumo.

## Campos do contexto (`tools_config.gitlab`)

| Campo | O que é |
|---|---|
| `host` | host da instância (sem `/api/v4`) |
| `groups` | grupos/namespaces dos repos do local |
| `check_project`, `check_ref` | repo e branch legíveis, usados no teste de acesso |
| `protected_mrs` | MRs fixos que não se fecham (título ou iid por repo) |
| `deploy_labels` | labels que disparam deploy, em que repos e quem as põe |

O gitflow por repo e os ambientes ficam em `gitflow` e `environments` do profile, não aqui.

## Teste de acesso

`check` do `tool.yml` (só leitura). Exit 3 = sem rede/VPN, host errado ou token inválido; sem chave no cofre, pedir ao usuário.
