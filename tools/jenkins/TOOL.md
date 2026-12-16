# Jenkins

Servidor de jobs. No fluxo AKP aparece quando uma ação operacional (ex.: gravar configuração num ambiente protegido, deploy legado) só pode ser feita por um job, porque a credencial de escrita mora no Jenkins e não com o agente.

## Quem usa

| Papel | Para quê |
|---|---|
| devops | conduzir os jobs operacionais do local (configuração de ambiente, infra) e ler o console |

## Acesso

- Navegador na sessão já autenticada do usuário. O agente não tem senha do Jenkins e não pede senha.
  - Playwright MCP em modo extensão (`@playwright/mcp --extension`) controlando uma aba do Chrome do usuário, ou o navegador do harness com a sessão dele.
  - Sinal de modo errado: só `about:blank` nas abas e `login_required` com o usuário logado.
- API JSON do Jenkins pela mesma sessão: `<url>/me/api/json` (quem está logado), `<url>/job/<job>/api/json` (`nextBuildNumber`), `<url>/job/<job>/<n>/api/json` (resultado), `<url>/job/<job>/<n>/consoleText`.
- Disparo: POST `<url>/job/<job>/build` (ou `buildWithParameters`) com o crumb da sessão (`/crumbIssuer/api/json`).
- Token de API (`JENKINS_USER` + `JENKINS_API_TOKEN`) só se o local fornecer; aí vale `curl -u` e as mesmas travas.

## Operações comuns

1. **Conferir sessão**: `/me/api/json`. Sem sessão → login salvo do cofre (ver Travas); sem login salvo → `login_required`, pedir ao usuário e esperar.
2. **Disparar**: ler `nextBuildNumber`, disparar, confirmar que esse build foi iniciado pelo mesmo `userId`.
3. **Inputs de pipeline** (`input` steps): preencher pelo nome do campo, conforme `job_inputs` do contexto; clicar em Proceed. Checkbox oculto por CSS: marcar via DOM.
4. **Acompanhar**: polling do build até terminar; ler `result` e só a cauda do console (sem linhas com token).
5. **Verificar o efeito fora do Jenkins** (ex.: ler a chave gravada no destino). Job SUCCESS não prova o efeito.

Economia: um único script de navegador conduz o job inteiro e devolve um JSON curto (`status`, `result`, inputs tratados, cauda do console). Nada de snapshot da página inteira nem screenshot; inspecionar a página só quando o JSON vier `unmapped` ou `error`. `--mode discover` (parar no primeiro input e só reportar a estrutura) quando o job mudar de formato.

## Travas

- Nunca pedir, digitar, mostrar ou guardar senha. Login: pelo cofre do harness (no OpenBot, `openbot_browser.list_logins` na aba do Jenkins e `submit_secret` com o loginId); sem login salvo, o humano entra.
- Build que afeta produção: só com aprovação humana explícita para aquela ação.
- Um build por vez por job e usuário (jobs operacionais em geral não são paralelo-seguros).
- Build com parâmetros de outra pessoa (`build_mismatch`): não tocar, relatar.
- Input desconhecido (`unmapped`): parar sem clicar, mostrar os campos; o build fica pendente e se retoma depois.
- Gate sem campo cuja mensagem não diz o ambiente: mostrar a mensagem ao usuário e perguntar.
- FAILURE: ler o console; não reexecutar às cegas.
- Saída e relatório sem token ou valor de segredo.

## Campos do contexto (`tools_config.jenkins`)

| Campo | O que é |
|---|---|
| `url` | URL base do Jenkins |
| `jobs` | propósito → nome do job (ex.: `kv_write`, `deploy_<sistema>`) |
| `job_inputs` | opcional: formato dos inputs de cada job (campo → valor esperado), com a data em que foi visto |

Quais ambientes exigem o job (em vez de escrita direta) fica na ferramenta de destino (ex.: `tools_config.consul.write_via`) e em `policies`.

## Teste de acesso

`check` do `tool.yml` testa só se o Jenkins responde. Sessão e permissão se confirmam no navegador com `/me/api/json`.
