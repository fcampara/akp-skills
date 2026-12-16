# SonarQube / SonarCloud

Análise estática de qualidade (issues, hotspots de segurança, cobertura, duplicação) com quality gate na pipeline ou no MR. No fluxo AKP: quality gate reprovado vira diagnóstico do `owner`, que diz o que falhou e se é do card.

## Quem usa

| Papel | Para quê |
|---|---|
| devops (ou o `owner` do contexto) | recebe todo quality gate reprovado; levanta a condição que falhou e encaminha |
| reviewer | lê issues novas do MR na revisão |
| tech-lead | recebe a correção do que é do card e distribui |

## Acesso

- Web API com `SONAR_TOKEN` (nome no cofre). Autenticação: token como usuário e senha vazia (`curl -u "$SONAR_TOKEN:"`) ou `Authorization: Bearer` nas versões que aceitam.
- SonarCloud: mesmo formato, com `organization` nas chamadas que pedem.
- Endpoints de leitura mais usados:
  - quality gate: `GET /api/qualitygates/project_status?projectKey=<key>` (com `&branch=<b>` ou `&pullRequest=<id>`)
  - issues: `GET /api/issues/search?componentKeys=<key>&resolved=false&inNewCodePeriod=true` (ou `&pullRequest=<id>`)
  - hotspots: `GET /api/hotspots/search?projectKey=<key>&status=TO_REVIEW`
  - métricas: `GET /api/measures/component?component=<key>&metricKeys=coverage,new_coverage,duplicated_lines_density,new_duplicated_lines_density`
- Script do pacote, só leitura: resumo de gate + issues de um PR/branch em poucas linhas (exit 0 gate OK, 1 reprovado, 4 sem análise, 3 erro):

```bash
python -I {engine_root}/tools/sonar/scripts/sonar_pr.py --token-file <cofre>/SONAR_TOKEN \
  --host https://sonarcloud.io --project <projectKey> (--pr N | --branch B) [--organization ORG]
```

- Saída grande: salvar em arquivo e extrair só os campos necessários (status do gate, condições `ERROR`, chave/regra/arquivo/linha das issues).

## Operações comuns

1. **Gate reprovado** (pipeline, MR ou sync): ler `project_status` e listar as condições com status `ERROR` (métrica, limite, valor).
2. **Separar o que é do card**: issues e hotspots em código novo do MR/branch × herdados de fora. Usar `pullRequest`/`branch` para recortar.
3. **Encaminhar**: correção do card → tech-lead (regra, arquivo:linha, sugestão). Mudança de regra ou de gate → humano de `rule_changes`, com a justificativa.
4. **Cobertura**: condição de cobertura em código novo reprovada → apontar os arquivos novos sem teste.

## Travas

- Só leitura. Nunca alterar quality gate, quality profile, regra, nova definição de código novo ou configuração do projeto.
- Marcar issue como falso positivo/aceita ou revisar hotspot (safe/fixed): só com ok humano.
- Não corrigir condição que não é do card; sinalizar.
- Token só por cofre ou variável de ambiente.

## Campos do contexto (`tools_config.sonar`)

| Campo | O que é |
|---|---|
| `host` | URL do servidor (ou `https://sonarcloud.io`) |
| `organization` | só SonarCloud |
| `projects` | repo → `projectKey` |
| `owner` | papel que recebe gate reprovado |
| `rule_changes` | humano que aprova mudança de regra ou gate |

## Teste de acesso

`check` do `tool.yml`: `/api/authentication/validate` deve responder `{"valid":true}`. `false` = token inválido ou expirado; erro de rede = host ou VPN.
