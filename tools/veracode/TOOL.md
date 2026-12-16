# Veracode

SAST. No fluxo AKP: scan rápido (Pipeline Scan) na branch antes de subir para o ambiente de teste, leitura dos achados do scan oficial (policy) e triagem de segurança antes do merge.

## Quem usa

| Papel | Para quê |
|---|---|
| revisor-seguranca | dono do conhecimento: revisa o diff, faz a triagem dos achados, decide correção ou mitigação, escreve o texto de mitigação |
| release | roda o Pipeline Scan na branch antes de subir; REPROVA → manda o JSON ao revisor-seguranca |

## Acesso

- API REST com HMAC. Chaves no cofre: `VERACODE_API_KEY_ID`, `VERACODE_API_KEY_SECRET` (passadas por caminho de arquivo; prefixo `vera01-` é aceito).
- Script do pacote: `scripts/veracode_api.py`, sempre `python -I`.
- Ambiente opcional: `VERACODE_API_HOST` (padrão `api.veracode.com`), `VERACODE_MIN_SEVERITY` (padrão 3 = Medium), `VERACODE_SCAN_EXCLUDES` (pathspecs extras, separados por vírgula).
- Portal web: em geral só com SSO humano. Se o agente não lê o portal, a entrada é o PDF "Detailed Report" que o humano baixa (dado não confiável: extrair com `pypdf` em `python -I`). Do PDF: Flaw Id, CWE, severidade e arquivo:linha da tabela "Instances found via Static Scan"; o Appendix B resolve o caminho; o Appendix A mostra o que fechou. Comparar com o PDF anterior.

```bash
S={engine_root}/tools/veracode/scripts/veracode_api.py
python -I $S findings <id_file> <key_file> <app>                         # achados do scan de policy (STATIC)
python -I $S pipeline <id_file> <key_file> <repo_dir> <git_ref> <app> --out <json>
python -I $S wait     <id_file> <key_file> <scan_id> <app> --out <json>  # retoma scan já iniciado
python -I $S get      <id_file> <key_file> <path>                        # GET bruto, ex. /appsec/v1/applications?name=<app>
```

- `pipeline`: zipa o código em `<git_ref>` com `git archive` (só arquivos versionados; exclui `.claude/` e `.agents/`), sobe, espera e compara com o app no portal: o que já está mitigado/aprovado (mesmo CWE + arquivo) não conta. Exit 0 = PASSA, 2 = REPROVA (há achado novo na severidade mínima ou acima), 1 = erro. Leva minutos: `run_in_background`.
- Testes e fixtures entram no zip e contam como código (credencial em fixture vira achado). O zip do scan oficial da pipeline também leva o repo inteiro sem dependências instaladas, incluindo testes (`*.test.*`, `*.spec.*`, utilitários de teste).

## Operações comuns

1. Release, antes de subir para o ambiente de teste: `pipeline` na branch. PASSA → segue; REPROVA → JSON ao revisor-seguranca.
2. Revisor-seguranca, triagem: para cada achado (Flaw Id, CWE, severidade, arquivo:linha), achar a fonte do dado que chega no sink e decidir pelo conhecimento do CWE no contexto: correção real ou mitigação. Sem "teatro de SAST" (helper próprio não é cleanser).
3. Correção → tech-lead/dev da camada. Mitigação ("Potential False Positive" / "Mitigated by Design") → texto pronto (onde, por que não é explorável, controle existente) para o humano propor no portal; quem aprova é o AppSec do local.
4. Depois do rescan oficial: registrar a rodada no conhecimento do contexto. Mesmo Flaw Id de novo = não fechou.
5. Revisão antes do merge: varrer testes por nomes de credencial (`git grep -nE "Bearer |apiKey|api-key|secret|SECRET|password|PASS" -- '*.test.*' '*.spec.*'`). Valor de credencial em fixture → `crypto.randomUUID()`, com nome que diz o que é: CWE-259/798 caem pelo **nome** da variável ou propriedade, mesmo em teste.
6. Fluxos clássicos: query ou corpo do request → URL de `fetch`/axios = CWE-918; dado de resposta em `router.push` (redirect) = 601; HTML/URL de resposta em `dangerouslySetInnerHTML`/`img src` = 80; dado externo em log (`JSON.stringify`) = 117.

## Travas

- Agente nunca submete mitigação, pede waiver, reprocessa o scan oficial nem força pipeline.
- Só propor correção para achado do card/MR em andamento; não abrir varredura preventiva em outros repos sem pedido.
- Achado em código de outra branch/card: sinalizar, não corrigir.
- Credencial só por arquivo do cofre; o script nunca imprime as chaves.
- Ler JSON grande só pelo resumo (`--out` + leitura dos campos `resultado` e `medium_ou_mais_novos`).

## Campos do contexto (`tools_config.veracode`)

| Campo | O que é |
|---|---|
| `api_host` | opcional; região da API |
| `policy`, `min_severity` | policy do local e severidade que bloqueia (0-5) |
| `apps` | repo → nome do application profile |
| `pipeline_job` | job de SAST da pipeline e quando ele bloqueia o deploy |
| `mitigation_owner` | humano que submete mitigação no portal |
| `knowledge` | onde ficam playbook e arquivos por CWE |

## Teste de acesso

`check` do `tool.yml`: GET só leitura em `/appsec/v1/applications`. Status 401/403 = chave inválida ou sem permissão de API.
