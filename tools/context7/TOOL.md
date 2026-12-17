# Context7

Documentação atual de bibliotecas, frameworks, SDKs e APIs públicas, na versão certa. Evita código escrito com API velha, opção renomeada ou default que mudou.

## Quem usa

- `tech-lead`: ao fixar contrato e plano que dependem de lib (versão, opção, comportamento).
- `dev-backend` e `dev-frontend`: antes de código, configuração ou comando que use lib pública, e antes de afirmar algo sobre a API dela.
- `reviewer`: no diff, para conferir uso de API na versão do repo (função removida ou depreciada, opção renomeada, default diferente). Só quando o diff usa API de lib de forma nova ou duvidosa; não em todo PR.
- Demais papéis não usam.

## Acesso

- MCP `context7`. Carregar as ferramentas antes, se forem adiadas (ex.: `ToolSearch select:mcp__context7__resolve-library-id,mcp__context7__query-docs`).
- Ordem: `resolve-library-id` (nome da lib + o que se quer) → `query-docs` com o `libraryId`, a `version` do repo e a linguagem.

## Ordem de fontes

1. Corpus do contexto (akp-knowledge): como o local usa a lib, padrões, contratos.
2. Lib interna do local (lista em `tools_config.context7.internal_libs`): fonte é o corpus e o código do repo da lib. Não consultar o Context7.
3. Lib pública: Context7, na versão do repo.
4. Context7 sem resposta: documentação oficial na web, dizendo a fonte.

## Operações comuns

1. **Versão**: ler do `package.json` e do lockfile do repo (ou `tools_config.context7.version_source`). Monorepo: a do pacote tocado.
2. **Consulta**: uma pergunta por conceito, específica (ex.: "NestJS 10 interceptors com async"), até 3 por dúvida.
3. **Registro**: no handoff ou no parecer, uma linha "Docs conferidas: <lib>@<versão> (<tema>)" ou "não conferido: <lib> (motivo)".

## Travas

- Nada de código, nome de cliente, dado pessoal, segredo, host interno ou nome de projeto do local na pergunta: ela sai para um serviço externo.
- Sem chute: se a doc não confirma, dizer que não foi conferido.
- Erro de cota ou sign-in: não repetir na mesma dúvida.
- Sub-agente de dev pode consultar (só leitura); o brief do tech lead lembra a regra.

## Campos do contexto (`tools_config.context7`)

| Campo | O que é |
|---|---|
| `internal_libs` | libs do local que não estão no Context7 (fonte: corpus e código) |
| `version_source` | opcional: onde ler a versão (padrão: `package.json` + lockfile) |

## Teste de acesso

Sem `check` de shell. Pelo MCP: `resolve-library-id` com uma lib pública conhecida. Falha de chave ou cota = seguir sem e avisar.
