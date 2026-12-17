# Registries de pacotes

Consulta, só leitura, dos registries de onde o local baixa e para onde publica pacotes: públicos (npmjs, Maven Central, PyPI, proxy do Go, NuGet) e privados (Nexus, Artifactory, GCP Artifact Registry, GitHub Packages, tags do Git). Vale para qualquer linguagem; o local declara os seus em `tools_config.registries.entries`.

Responde "que versões existem?", "a versão X já foi publicada?", "qual é a última?" e "de onde vem este pacote?". Como a API funciona é com o Context7 (lib pública) ou com o corpus (lib interna).

## Quem usa

- `tech-lead`: ao fixar versão de lib no contrato; confere se o número novo está livre e se a dependência existe.
- `dev-backend` e `dev-frontend`: antes de subir ou fixar versão de dependência; portão "lib publicada antes de mesclar o app" (`exists`).
- `reviewer`: versão do diff existe no registry certo; pacote interno não vem de registry público.
- `release`: depois do merge da lib, confirma a publicação (`exists`) antes de liberar os apps; versão já publicada não se refaz.
- `devops`: teste de acesso e diagnóstico de pipeline que falha por pacote ausente.
- `revisor-seguranca`: nome interno encontrado em registry público (dependency confusion).

## Acesso

`python -I {engine_root}/tools/registries/scripts/registry_query.py --profile {context_root}/.akp/profile.yml <comando>` (stdlib + PyYAML do akp-knowledge). Sem profile: `--url <base> --ecosystem <eco> [--auth basic|bearer|gcloud --secret-env NOME | --secret-file CAMINHO]`.

| Comando | O que faz | Exit |
|---|---|---|
| `route <eco> <pacote>` | qual registry atende o pacote | 0 / 2 |
| `latest <eco> <pacote>` | última versão (dist-tag `latest`, `<release>` do Maven, `@latest` do Go) | 0 / 1 / 3 |
| `versions <eco> <pacote> [--limit N]` | versões publicadas | 0 / 1 / 3 |
| `exists <eco> <pacote> <versão>` | a versão está publicada? | 0 sim / 1 não / 3 erro |
| `check` | testa cada registry com o `check_package` dele | 0 / 1 / 3 |

`--json` para saída de máquina. Exit 2 = uso ou rota inválida; 3 = rede, auth ou registry.

## Ecossistemas e provedores

| Ecossistema | `pacote` | Protocolo lido | Serve para |
|---|---|---|---|
| `npm` | `nome` ou `@escopo/nome` | packument (`<url>/<pacote>`) | npmjs, Nexus, Artifactory, GCP, GitHub Packages |
| `maven` / `gradle` | `grupo:artefato` | `maven-metadata.xml` | Maven Central, Nexus 2 e 3, Artifactory, GCP |
| `pypi` | `nome` | simple API (PEP 691/700, HTML como reserva) | PyPI, Nexus, Artifactory, GCP |
| `go` | caminho do módulo | protocolo GOPROXY (`@v/list`, `@latest`); `provider: git` lê as tags `vX.Y.Z` | proxy.golang.org, Athens, Nexus, GCP; GitLab/GitHub direto |
| `nuget` | id | v3 flat container | nuget.org, Nexus, Artifactory |

Provedor é rótulo mais o tipo de auth: `gcp` usa `auth.type: gcloud` (`gcloud auth print-access-token`); Nexus e Artifactory costumam usar `basic`; GitHub Packages, `bearer`. Busca por API própria do provedor (ex.: Nexus `GET /service/rest/v1/search?repository=&name=`, `gcloud artifacts versions list --package --repository --location`) só para diagnóstico, quando o protocolo padrão não basta.

## Rota

1. Registry `private` cujo `match` casa com o pacote vence, mesmo que um público também case.
2. Senão, outro registry cujo `match` casa.
3. Senão, o `default: true` do ecossistema (em geral o público).

`match` usa glob (`@empresa/*`, `br.com.empresa.*:*`, `git.empresa.com/*`). Escopos e grupos internos sempre num `match` privado: é isso que impede consultar ou instalar pacote interno do registry público.

## Operações comuns

1. **Lib publicada antes do app**: `exists npm @escopo/lib 1.4.0` = 0 libera o bump nos apps; 1 = esperar a pipeline da lib.
2. **Número de versão livre**: `exists` = 0 numa versão que a entrega pretende usar → a entrega sobe a versão (publicada não se refaz).
3. **Bump de dependência**: `versions` para ver o salto (pré-release, major) e ler o CHANGELOG entre as versões.
4. **Pipeline com pacote ausente**: `route` + `exists` mostram se falta publicar ou se o repo aponta para o registry errado.
5. **Registro**: no handoff, uma linha "Registry: <pacote>@<versão> em <id> (existe | não existe)".

## Travas

- Só leitura. Publicar, despublicar, depreciar ou mudar dist-tag é da pipeline do repo.
- Pacote interno nunca é consultado nem instalado de registry público. Nome interno achado num público = alerta ao `revisor-seguranca`.
- Credencial só por cofre (`auth.secret` é o nome) ou variável de ambiente; nunca na URL, em comando impresso, log ou mensagem. Credencial versionada num `.npmrc`/`settings.xml` do repo é achado de segurança.
- 401/403 ou fora do ar: dizer o que não foi conferido; não trocar de registry nem de conta.
- Versão vinda de dist-tag que não é estável (ex.: `8.0.0-arch-2`) é reportada como está; quem decide é o dono da lib.

## Campos do contexto (`tools_config.registries.entries`, lista)

| Campo | Obrigatório | O que é |
|---|---|---|
| `id` | sim | nome curto do registry |
| `ecosystem` | sim | `npm`, `maven`, `gradle`, `pypi`, `go`, `nuget` |
| `visibility` | sim | `public` ou `private` |
| `url` | sim (exceto `provider: git`) | base do protocolo (npm: raiz do registry; Maven: raiz do repositório; PyPI: índice `/simple/`; Go: raiz do proxy; NuGet: flat container) |
| `provider` | não | `npmjs`, `nexus`, `artifactory`, `gcp`, `github`, `git`, `maven-central`, `goproxy`... |
| `match` | privados | globs dos pacotes que este registry atende |
| `default` | um por ecossistema | reserva quando nenhum `match` casa |
| `auth` | não | `{type: none|basic|bearer|gcloud, secret: NOME_NO_COFRE}` |
| `publish` / `publish_to` | não | se a pipeline publica aqui / URLs de deploy (informativo) |
| `check_package` | não | pacote estável usado no `check` |

Exemplo de outro local (GCP):

```yaml
registries:
  entries:
    - {id: npmjs, ecosystem: npm, visibility: public, url: https://registry.npmjs.org/, default: true, check_package: react}
    - id: gar-npm
      ecosystem: npm
      visibility: private
      provider: gcp
      url: https://<regiao>-npm.pkg.dev/<projeto>/<repositorio>/
      match: ["@empresa/*"]
      auth: {type: gcloud}
    - id: gar-maven
      ecosystem: maven
      visibility: private
      provider: gcp
      url: https://<regiao>-maven.pkg.dev/<projeto>/<repositorio>/
      match: ["com.empresa.*:*"]
      auth: {type: gcloud}
```

## Teste de acesso

`registry_query.py --profile {context_root}/.akp/profile.yml check`: uma linha OK/FAIL/SKIP por registry. Registry sem `check_package` é pulado.
