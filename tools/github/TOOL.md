# GitHub

Host dos repositórios, PRs, checks e Actions. No fluxo AKP é onde a entrega vira branch, PR, pipeline e deploy. Usado no lugar de `gitlab` quando `git.host: github` no profile (MR vira PR).

## Quem usa

| Papel | Para quê |
|---|---|
| devops | commit, push e PR (skill `akp-git`); vigia de PR; diagnóstico de pipeline |
| release | merge e deploy conforme o gitflow; plan do Atlantis (ver `atlantis`) |
| tech-lead / reviewer / revisor-seguranca | ler PR, diff, checks e comentários |

## Acesso

- `git` para clone, branch, commit e push; `gh` quando instalado.
- API REST com `GH_TOKEN` (nome no cofre). Nunca o valor no comando. Onde o contexto proíbe o app/MCP do GitHub, só token + API/`gh`.
- Scripts do pacote, só leitura (stdlib Python):

```bash
python -I {engine_root}/tools/github/scripts/github_ci.py --token-file <cofre>/GH_TOKEN \
  status   --repo <org/repo> (--pr N | --ref BRANCH [--sha SHA])   # retrato dos checks
  wait     --repo <org/repo> (--pr N | --ref BRANCH)               # polling; rodar em segundo plano
  branches --repo <org/repo> --key <CHAVE> [--base develop]        # branches e PRs com a chave
  comments --repo <org/repo> --pr N [--grep TEXTO] [--user LOGIN]  # comentários (ex.: saída do Atlantis)

python -I {engine_root}/tools/github/scripts/pr_watch.py --token-file <cofre>/GH_TOKEN \
  --repo <org/repo> --state <arquivo.json> [--robots sonar,wiz] [--review-bots 'login=regex'] [--keys DIR-,DEP-]
```

- `status`/`wait`: exit 0 tudo verde, 1 algum check falhou, 4 pendente/outro, 2 tempo esgotado (`wait`), 3 erro.
- `pr_watch.py` (vigia de PR): uma passada, feita para rotina (ex.: a cada 15 min, seg–sex em horário comercial; o agendamento é da rotina do OpenBot, não do script). Lista PRs abertos do fluxo (título ou branch com a chave), confere pipeline e robôs, e imprime um lote só por PR com o que falhou. Guarda em `--state` o que já avisou (anti-repetição). Sem novidade → imprime `NADA` e exit 0. PR com tudo verde → `PRONTO` (vai à aprovação humana).

## Operações comuns

1. Antes de branch/PR/merge/deploy: ler o gitflow do repo no contexto.
2. Abrir PR pelo template do repo; alvo = branch-base do gitflow. Se o contexto exige PR na branch default primeiro e depois na develop, seguir.
3. Esperar pipeline com `wait` em segundo plano.
4. Pipeline verde não prova deploy: conferir a versão no ar pela ferramenta do local.

## Travas

- Merge em produção/INT/PRD: só com aprovação humana explícita por entrega. Merge automático só onde o gitflow/policies do contexto permitirem.
- Nunca commit direto em branch-base nem force push em branch de ambiente.
- Sem acesso a um repo (403/404): bloqueio registrado; nunca fork/cópia/outra conta.
- Scripts só leitura; escrita (merge, label, comentário) é ação do agente com as travas acima.
- Log e JSON grandes: salvar em arquivo e ler só o resumo.

## Campos do contexto (`tools_config.github`)

| Campo | O que é |
|---|---|
| `org` | organização dos repos |
| `check_repo`, `default_branch` | repo e branch legíveis, usados no teste de acesso |
| `protected_prs` | PRs fixos que não se fecham |
| `deploy_labels` | labels que disparam deploy e quem as põe |
| `robots` | checks/robôs que o vigia espera (ex.: sonar, wiz; revisores de IA ficam em ai-tools, categoria review) |

Gitflow por repo e ambientes ficam em `gitflow`/`environments` do profile.

## GitLab → GitHub

| GitLab | GitHub |
|---|---|
| MR | PR (`gh pr create`) |
| pipeline do MR | check-runs / Actions do PR (`status --pr`) |
| `GITLAB_TOKEN`, `PRIVATE-TOKEN` | `GH_TOKEN`, `Authorization: Bearer` |
| `.gitlab/merge_request_templates` | `.github/pull_request_template*` |
| label de deploy | label ou workflow, conforme o repo |
