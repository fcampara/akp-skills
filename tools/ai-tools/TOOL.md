# Ferramentas de IA (encaixe por categoria)

Um só lugar para plugar qualquer ferramenta de IA no fluxo (a da empresa, Copilot, CodeRabbit etc.). O engine não conhece nenhuma: cada uma é uma entrada do contexto em `tools_config.ai-tools.tools`, com uma **categoria** que diz onde ela entra no fluxo e quais campos usa. Somar ou trocar uma ferramenta é só configuração.

## Categorias

| Categoria | Onde entra | Campos próprios | Quem usa |
|---|---|---|---|
| `review` | Revisão do PR (a IA aparece como revisor ou check) | `login`, `block_regex`, `ui_url` | reviewer, revisor-seguranca, revisor-mudancas, devops (vigia), release |
| `platform` | Comandar a plataforma da IA (criar tarefa, agente, workflow; investigar execuções) | `plugin`, `owner`, `requires` (ex.: vpn, gcloud) | quem for o `owner` |
| `codegen` | Gerar ou propor código | `entrypoint`, `owner` | backend, frontend (sempre via PR e revisão normal) |
| `test` | Gerar ou analisar testes | `entrypoint`, `owner` | qa |
| `docs` | Gerar ou revisar documentação | `entrypoint`, `owner` | tech lead, refinamento |

Uma mesma ferramenta pode ter várias categorias (`category: [review, platform]`). É o caso do SHIFT: revisa PR e tem plugin de comando.
Categoria nova: acrescentar em `categories` do contexto (nome, onde entra, quem usa, regra), sem mexer no engine.

## Regras comuns (valem para todas as categorias)
1. É **mais um insumo**. Nossos revisores e a aprovação humana continuam obrigatórios.
2. Cada achado ou sugestão é verificado no código. Concordou: vira item de ajuste. Discordou: motivo curto na atividade.
3. Ler e investigar é livre. Criar ou alterar algo na plataforma da IA precisa do OK do Felipe.
4. Segredos só pelo cofre; `requires` diz o que precisa estar ligado (VPN, login).

## Categoria `review`

A IA aparece normalmente como **revisor** (usuário de robô, ex.: `algum-robo[bot]`), com veredito no texto ou no estado da revisão. Se aparece como check, vai em `robots` da ferramenta `github`.

| Papel | O que faz |
|---|---|
| reviewer | lê a revisão de IA junto da sua: concorda, discorda ou já cobriu |
| revisor-seguranca | confere os achados de segurança |
| revisor-mudancas | confere se os achados batem com o escopo e a regra de negócio |
| devops | o vigia de PR espera a revisão do commit atual e avisa se pediu mudança |
| release | só considera o PR pronto sem pendência aberta da revisão de IA |

Revisão sobre commit antigo vale como "esperando".

Vigia de PR (monte o `--review-bots` com as ferramentas de categoria `review`):
```bash
python -I {engine_root}/tools/github/scripts/pr_watch.py --repo <org/repo> --state <arq> --robots <checks> --review-bots '<login>=<regex>,<login2>'
```
Falhou: estado `CHANGES_REQUESTED` ou texto que casa com a regex. Esperando: sem revisão do commit atual. Resto: verde.

Ler a revisão de um PR (só leitura; os revisores vêm de `tools_config.ai-tools.tools` com categoria `review`, no formato `login=regex`):
```bash
python -I {engine_root}/tools/ai-tools/scripts/ai_reviews.py --repo <org/repo> --pr <n> --token-file <cofre>/GH_TOKEN --reviewers '<login>=<regex>'
```
Imprime por revisor o veredito (BLOQUEIA, OK, ESPERANDO, DESATUALIZADA), o resumo e os comentários em linha (arquivo:linha). Cada achado é verificado no código antes de virar tarefa.

## Categoria `platform`
Registrar plugin ou CLI, dono e pré-requisitos. Investigar é leitura (livre). Criar, alterar ou apagar na plataforma: OK do Felipe.

## Adicionar uma ferramenta de IA
1. Escolher a categoria (ou categorias).
2. Acrescentar a entrada em `tools_config.ai-tools.tools` com os campos da categoria.
3. `review`: descobrir login e texto do veredito num PR real e pôr `login=regex` no `--review-bots` da rotina.
4. Os papéis que usam a categoria já leem a lista; nada muda no engine.

## Campos comuns (`tools_config.ai-tools.tools[]`)

| Campo | O que é |
|---|---|
| `id` | nome curto |
| `category` | uma ou mais categorias |
| `enabled` | liga ou desliga sem apagar |
| `owner` | papel que opera |
| `notes` | plugin, pré-requisitos, limites |
