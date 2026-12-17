# Modelos de IA

Consulta, só leitura, dos modelos de IA que o local pode usar: lista o que a fonte oferece, testa se um modelo responde e compara com o que o profile declara. Vale para gateway LiteLLM, qualquer API no formato OpenAI (OpenRouter, vLLM, Ollama), a API da Anthropic ou só a lista do harness.

Duas metades, em lugares diferentes:

| O quê | Onde | Quem decide |
|---|---|---|
| **Como consultar** (provedor, variáveis, o que não é de chat) | `tools_config.ai-models` no profile | o local, uma vez |
| **O que usar** (lista conferida, data, modelo e reservas de cada nível) | `models` no profile (forma em `roles/team.yml` `models`) | o orquestrador, com o humano |

## Quem usa

- `orquestrador`: mantém `models` no profile; confere a lista antes do prazo (`max_age_days`) e antes de trocar um nível; aplica os níveis nos agentes do harness.
- `devops`: diagnostica o gateway (fora do ar, 401/403, modelo some da lista).
- Qualquer papel que receber "modelo recusado" segue `models.on_rejected` e avisa o orquestrador.

## Acesso

`python -I {engine_root}/tools/ai-models/scripts/models_query.py --profile {context_root}/.akp/profile.yml <comando>`. Sem profile: `--provider <p> --base-url-env NOME --auth-env NOME`.

| Comando | O que faz | Exit |
|---|---|---|
| `list [--all] [--yaml]` | modelos da fonte; `--all` inclui embedding e rerank; `--yaml` imprime o trecho `models.available` com a data de hoje | 0 / 3 |
| `probe <modelo>` | chamada mínima (`max_tokens: 1`): prova que o modelo responde | 0 ok / 1 recusado / 3 |
| `check [--probe]` | compara `models` do profile com a fonte: nível ou reserva que sumiu (erro), modelo novo ou removido, data vencida (aviso); `--probe` testa cada modelo dos níveis | 0 / 1 / 3 |

`--json` para saída de máquina. Exit 2 = uso ou config.

## Provedores

| `provider` | Lista | Detalhe | Teste (`probe_api`) |
|---|---|---|---|
| `litellm` | `GET /v1/models` | `GET /model/info`: provedor por trás de cada nome (bedrock, oci...) | `anthropic` (`POST /v1/messages`) |
| `openai-compatible` | `GET /v1/models` | — | `openai` (`POST /v1/chat/completions`) |
| `anthropic` | `GET /v1/models` paginado (`after_id`), cabeçalhos `x-api-key` e `anthropic-version` | — | `anthropic` |
| `harness` | lista do harness (OpenBot: `openbot.list_models`) | — | uso real do agente |

## Operações comuns

1. **Conferência periódica** (prazo de `max_age_days` ou aviso do `akp-config check`): `check`. Sem erro → gravar `models.checked_at`. Com aviso de modelo novo → avaliar com o humano antes de usar.
2. **Trocar o modelo de um nível**: `probe <novo>` → atualizar `models.tiers.<nível>` com data e motivo → aplicar nos agentes (adapter do harness, ex. `harness-openbot` passo e).
3. **Modelo recusado em uso** (ex.: 400 de modelo inválido): seguir `models.on_rejected`; `check` mostra se ele saiu da fonte.
4. **Montar a lista do zero**: `list --yaml`, colar em `models`, revisar as notas.

## Travas

- Só leitura. Chave, rota, limite e orçamento do gateway são do dono do gateway.
- A lista do harness ou da fonte não prova que o modelo responde; `probe` antes de pôr num nível.
- `probe` custa tokens: um por modelo, nunca em loop nem em rotina sem pedido.
- Chave e endereço só por variável de ambiente ou cofre (`auth_env`, `base_url_env` são nomes); nunca o valor no profile, log ou mensagem.
- 401/403 ou fora do ar: dizer o que não foi conferido; não trocar de gateway nem de chave.

## Campos do contexto (`tools_config.ai-models`)

| Campo | Obrigatório | O que é |
|---|---|---|
| `provider` | sim | `litellm`, `openai-compatible`, `anthropic` ou `harness` |
| `base_url_env` | não `harness` | variável (ou lista) com o endereço; `anthropic` tem padrão público |
| `base_url` | não | endereço fixo, só se for público e sem segredo |
| `auth_env` | não `harness` | variável (ou lista, a primeira com valor vence) com a chave |
| `probe_api` | não | `anthropic` ou `openai`; padrão pelo provider |
| `anthropic_version` | não | cabeçalho `anthropic-version` (padrão `2023-06-01`) |
| `exclude` | não | globs que não são de chat (padrão: `*embed*`, `*rerank*`, `*whisper*`, `*tts*`, `*moderation*`, `*image*`) |
| `notes` | não | observações do local (alias, reserva própria do gateway) |

Exemplo de outro local (OpenRouter):

```yaml
tools: [ai-models]
tools_config:
  ai-models:
    provider: openai-compatible
    base_url: https://openrouter.ai/api
    auth_env: OPENROUTER_API_KEY
models:
  source: { kind: tool, ref: ai-models }
```

## Teste de acesso

`models_query.py --profile {context_root}/.akp/profile.yml list`: lista os modelos de chat. 3 = endereço, chave ou rede.
