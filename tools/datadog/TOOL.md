# Datadog

Observabilidade (logs, traces/APM, métricas, RUM, monitores, incidentes). No fluxo AKP: causa raiz quando o QA reprova ou um bug chega, evidência antes/depois de um deploy e vigilância pós-produção quando pedida.

## Quem usa

| Papel | Para quê |
|---|---|
| bug-hunter | dono da leitura: linha do tempo, causa raiz e evidência do dossiê de bug |
| devops | saúde de serviço, erro de infra, efeito de config |
| qa | evidência de critério que depende de log ou métrica (quando o critério pede) |
| release | conferir que o deploy não trouxe erro novo (quando o fluxo pede) |

## Acesso

- MCP do Datadog (`datadog`), com o sign-in do usuário.
- Antes de consultar um domínio: `load_datadog_skill` (ex.: `datadog/logs`, `datadog/traces`) e `list_datadog_skills` em paralelo; os guias trazem sintaxe de consulta e armadilhas.
- Leitura preferencial por `execute_code`: um script faz várias chamadas, cruza produtos e devolve só o necessário. Achar a operação com `search_datadog_sdk`. Ferramenta nomeada (`search_datadog_logs`, `get_datadog_trace`, `get_datadog_metric`...) só se não houver operação no SDK.
- Fora do MCP (CI ou script): API com `DD_API_KEY` + `DD_APP_KEY`, só se o local fornecer; mesmas travas.

## Operações comuns

1. **Recortar**: sempre `service:<service> env:<env_tag>` e janela de tempo (início do sintoma até agora; antes/depois do deploy).
2. **Logs de erro**: agregar por mensagem/status/endpoint antes de ler linhas; ler só amostras.
3. **Trace**: do erro ao trace (`trace_id`), mostrar o span que falhou e o serviço a jusante.
4. **Métrica antes/depois**: taxa de erro, latência p95/p99, throughput do service na janela do deploy.
5. **Monitores e incidentes**: listar os que dispararam na janela.
6. **Dossiê**: linha do tempo com horários, consulta usada (para alguém repetir) e o número que prova; sem copiar payload.

Ambientes sem dados no Datadog (`environments_covered`): usar a ferramenta de saúde/logs que o contexto indicar.

## Travas

- Só leitura. Criar, editar, mutar ou apagar monitor, dashboard, notebook, SLO ou incidente: só com ok humano.
- `execute_code_write` e ferramentas de escrita: só com ok humano.
- Nunca levar dado pessoal, de cliente, token ou segredo de log para relatório, tracker ou mensagem; mascarar.
- Não ler resposta inteira: devolver só campos necessários; resultado grande vai para arquivo.
- Sub-agente: só leitura, uma frente por sub-agente.

## Campos do contexto (`tools_config.datadog`)

| Campo | O que é |
|---|---|
| `site` | site do Datadog da conta |
| `services` | app/repo → nome do service |
| `env_tags` | ambiente do profile → valor da tag `env` |
| `environments_covered` | ambientes que têm dados no Datadog |

## Teste de acesso

Sem `check` de shell. Pelo MCP: uma consulta mínima só leitura (ex.: `search_datadog_monitors` com limite 1). Erro de autenticação = pedir sign-in do usuário no MCP.
