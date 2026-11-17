# AKP Config — dono da configuração e da saúde da instalação (design)

Data: 2026-11-17
Status: abordagem A aprovada; revisão do builder incorporada; pendente de plano de implementação
Repo: `~/projects/akp` (engine). Skill nova `akp-config`; ajustes em `akp-init`, `using-akp`, hook `session-start` e nas skills que resolvem contexto.

## 1. Problema

- **Dependência ausente quebra no meio.** `python3` (e PyYAML/jsonschema) só é conferido no relatório final do `akp-init`, sem bloquear. As skills `akp-knowledge`, `akp-analyse` e `akp-git` chamam `python3 .../script.py` direto. Caso real: máquina sem Python configurado → skill falha com erro que não aponta a causa.
- **Configuração sem dono depois do init.** O `akp-init` proíbe preencher `profile.yml`. Depois dele, ninguém edita `context`, `label`, `paths.*`, `tracker`, `capabilities`, `git.*`, `packs` — só à mão. O registry (`~/.akp/config.yml`) também só é tocado no init.
- **Profile não é validado em uso.** `contracts/profile.schema.json` existe, mas só os testes usam. Campo errado (ou pack listado que não existe em `.akp/packs/`) aparece quando outra skill quebra.
- **Regra de resolução duplicada.** A tabela "registry ausente / profile ausente → akp-init" e a ordem `--context` → `AKP_CONTEXT` → registry estão copiadas em `akp-analyse`, `akp-knowledge`, `akp-agent-md`, `akp-refine`, `akp-git`, `akp-implement`, `using-akp`. A lógica real já mora em um só lugar (`skills/akp-knowledge/scripts/context_root.py`).

## 2. Objetivo

1. Uma skill, `akp-config`, dona de **conferir** e **alterar** a configuração do AKP (registry + profile do contexto).
2. Toda sessão avisa cedo, em shell, se o runtime do engine estiver faltando — antes de qualquer skill tentar rodar Python.
3. As outras skills param de reexplicar a resolução: falhou → `akp-config`.

**Não-objetivos:**

- Editar conteúdo de playbooks ou packs (`.akp/playbooks/*.md`, `.akp/packs/*/`). `akp-config` só liga/desliga packs na lista ativa.
- Instalar dependências sozinho (pip, Node). Só diz o comando.
- Mudar a ordem de resolução de `context_root`, o formato do registry/profile ou apertar o `profile.schema.json`.
- Bloquear a sessão quando algo falta (o hook só avisa).
- Preencher o profile por inferência do código (continua sendo do humano / `akp-analyse` pedindo `repos_root`).

**Anti-objetivos (falha mesmo se "funcionar"):**

- Hook que deixa a abertura de sessão lenta ou que quebra a sessão se o Python faltar.
- `set` que grava profile inválido ou altera arquivo sem mostrar o que muda.
- Voltar a espalhar regra de configuração pelas skills.

## 3. Abordagens consideradas

| | Abordagem | Troca | Escolha |
|---|---|---|---|
| A | Skill `akp-config` (`check` + `set`), preflight em shell no hook, init fica só com instalação, demais skills apontam para `akp-config` | Mais arquivos tocados agora; uma fonte só depois | **Escolhida pelo humano** |
| B | Só hook + script doctor, sem skill | Mínimo; edição segue manual | Descartada: não resolve "alterar configuração" |
| C | Estender `akp-init` para rodar de novo como doctor/edição | Sem skill nova; mistura instalação com manutenção e contradiz a regra do init de não tocar o profile | Descartada |

## 4. Desenho

### 4.1 Peças

| Peça | Caminho | Linguagem | Papel |
|---|---|---|---|
| Skill | `skills/akp-config/SKILL.md` | — | Persona, portão, modos `check` e `set`, saída |
| Preflight | `skills/akp-config/scripts/preflight.sh` | bash | Runtime do engine: `python3`, `fnm`, `git`, `npx`, import de `yaml` + `jsonschema`. Não depende de Python. |
| CLI | `skills/akp-config/scripts/akp_config.py` | Python | `check` (registry + profile + paths + packs) e `set` (edição validada). |
| Testes | `skills/akp-config/scripts/tests/` (pytest) e `tests/hooks/` (bash) | | |

Decisão: preflight em **shell** porque é justamente o Python que pode faltar. O CLI Python só roda se o preflight passar.

**Como achar código de outras skills** (decisão minha). Skills podem ser instaladas soltas (`npx skills`), então caminho relativo à pasta irmã não é confiável. `akp_config.py` lê `engine_root` de `~/.akp/config.yml` (fallback: `plugin_root` impresso pelo hook, mesmo padrão do `bugfix-tdd`) e usa a partir dele: `{engine_root}/skills/akp-knowledge/scripts/context_root.py`, `{engine_root}/skills/akp-knowledge/contracts/profile.schema.json`, `{engine_root}/skills/akp-init/templates/context/`. `engine_root` ausente ou sem esses arquivos → erro "rode akp-init". Sem cópias locais: a fonte única é o clone do engine.

### 4.2 `check`

Ordem, parando no primeiro bloco que impede o próximo:

1. **Runtime** (`preflight.sh`): cada item `ok | faltando + comando`.
   - `python3` → "instale Python 3".
   - `yaml`/`jsonschema` → `pip install -r {engine_root}/skills/akp-knowledge/scripts/requirements.txt`.
   - `fnm` → pedido do humano: o runtime Node do engine é gerenciado pelo `fnm` (é dele que vêm `node`/`npx`). Ausente → **erro** com `curl -fsSL https://fnm.vercel.app/install | bash`. Presente mas sem Node ativo (`fnm current` = `none`) → aviso `fnm install --lts && fnm default lts-latest`.
   - `git` → instalar git. `npx` → aviso (só afeta install multi-harness).
   - Hook e preflight não dependem do shell interativo: se `fnm` não estiver no `PATH`, procurar também em `~/.local/share/fnm` e `~/.fnm` antes de declarar ausente.
2. **Registry**: arquivo existe, YAML válido, `engine_root` existe, cada `contexts[].context_root` existe, `default_context` aponta para nome existente.
3. **Contexto resolvido** (via `context_root.resolve_context_root`, respeitando `--context`/`AKP_CONTEXT`). Sem contexto registrado, ou 2+ contextos sem default e sem `--context`/`AKP_CONTEXT` → **aviso** (exit 0) com a correção (`akp-config set default <nome>` ou `--context`); blocos 4–5 são pulados. Não é erro: é o estado normal logo após o init (decisão minha).
4. **Profile**: existe; valida contra `profile.schema.json`; esqueleto não preenchido (`context`/`label`/`paths.repos_root` vazios) = **aviso "não preenchido"**, não erro; `paths.*` relativos existem dentro do `context_root`, `repos_root` existe.
   - **Chaves desconhecidas** (decisão minha): o schema continua permissivo (`additionalProperties: true`). `akp_config.py` mantém uma lista de chaves conhecidas (as do schema + `packs` e `graph`, que o profile CERC já usa) e emite **aviso** para chave fora dela (pega `paths.repo_root`, `trackr`). Dentro de `capabilities.<nome>` e `graph` não há aviso (abertos por desenho).
   - **Packs**: lista ativa = mesma regra do loader (`akp-analyse/scripts/packs.py`): `packs:` do profile se não vazio, senão `.akp/packs/packs.yml` (`active:`/`packs:`). Cada pack ativo precisa de `.akp/packs/<nome>/pack.yml` (pasta sem `pack.yml` = erro, porque o loader ignora). Profile e `packs.yml` ambos preenchidos e diferentes → aviso "profile prevalece; packs.yml ignorado".
5. **Capabilities**: lista o que o profile declara (`required` / `optional`) e, quando há `cli`, confere `command -v`. MCP não é conferido pelo script (não enxerga MCP); a skill pode conferir pelas tools do harness e reportar.

Saída: tabela `ok | aviso | erro` por item, com comando de correção quando conhecido. `--json` para consumo pelas outras skills. Exit code: `0` sem erro, `1` com erro (avisos não falham). `--all` verifica todos os contextos registrados; padrão: só o resolvido.

### 4.3 `set`

Escopo editável:

- **Registry**: `context add <nome> <context_root>`, `context remove <nome>`, `default <nome>`, `engine_root <path>`.
- **Profile** (do contexto resolvido): qualquer chave por caminho pontuado (`paths.repos_root`, `tracker.type`, `git.branch_pattern`, `capabilities.jira.level`, …), `packs add|remove <nome>`.

Regras:

1. Carrega, aplica em memória, **valida contra o schema**; inválido → não grava, mostra o erro.
2. Mostra o diff (antes/depois) e **pede confirmação** do humano antes de gravar (a skill conduz; o CLI tem `--dry-run`, que só imprime o diff, e `--yes` para gravar).
3. Chave fora da lista de conhecidas → avisa "chave desconhecida" e exige confirmação explícita.
4. `context add` com `context_root` sem `.akp/` → oferece copiar o esqueleto (mesma fonte do init), nunca sobrescreve.
5. `packs add|remove` exige `.akp/packs/<nome>/pack.yml`. Não inventa pack. Edita **a lista que o loader usa hoje** (decisão minha): `packs:` do profile se não vazio; senão `packs.yml` se existir; senão cria `packs:` no profile. Nunca desliga em silêncio os packs que vinham do `packs.yml`.
6. `git.delivery_comment.enabled: true` só com pedido explícito do humano (mesma cautela do init).
7. Remover contexto do registry não apaga a pasta do corpus.
8. Após gravar, roda `check` do bloco afetado.

Decisão (minha): manter PyYAML (sem dependência nova). PyYAML descarta comentários; se o arquivo tiver comentários, o diff avisa que serão perdidos e pede confirmação explícita. Ordem das chaves preservada (`sort_keys=False`).

### 4.4 Hook `session-start`

- Roda `preflight.sh` com timeout curto. Nada faltando → contexto injetado igual ao de hoje.
- Algo faltando (ex.: `python3` ou `fnm`) → acrescenta ao contexto injetado: `AKP: runtime incompleto (<itens>). Rode akp-config check antes de skills akp-*.`
- Nunca muda o exit code do hook; falha do próprio preflight vira aviso, não erro (`set -e` não pode derrubar o hook).
- Não roda o `check` Python no hook (custo e dependência).

### 4.5 `akp-init`

- Continua: instalar plugin, criar registry, registrar contexto opcional, copiar esqueleto. Continua **não** preenchendo o profile.
- Relatório de dependências sem tabela própria (decisão minha): roda sempre `preflight.sh`; se passar, roda `akp_config.py check` completo e cola o resultado. Python ausente → cola só o preflight. Exit 1 do `check` é **exibido, não bloqueia** o init.
- Ao final, se registrou contexto: oferece "preencher o profile agora? → `akp-config set`".

### 4.6 Demais skills e `using-akp`

- Em `akp-analyse`, `akp-knowledge`, `akp-agent-md`, `akp-refine`, `akp-git`, `akp-implement`: a tabela de situações (registry ausente, profile ausente, múltiplos contextos) vira referência curta: ordem de resolução (uma linha) + "erro de configuração ou runtime → `akp-config check`; registry inexistente → `akp-init`". Regras específicas de cada skill permanecem (ex.: analyse perguntar `repos_root` vazio — passa a gravar via `akp-config set` com confirmação).
- `using-akp`: rota "configurar / alterar config / validar instalação / dependência faltando" → `akp-config`.
- `.skills.json`: incluir `skills/akp-config`.

### 4.7 Fronteira init × config

| Situação | Skill |
|---|---|
| Nada instalado / sem `~/.akp/config.yml` / plugin não instalado | `akp-init` |
| Registry existe; conferir, corrigir, registrar outro contexto, editar profile, ligar pack | `akp-config` |

## 5. Testes

- pytest (`akp_config.py`): registry ausente/inválido/default órfão; 2+ contextos sem default (aviso, exit 0); profile esqueleto (aviso), inválido (erro), chave desconhecida (aviso), pack inexistente ou sem `pack.yml` (erro), profile × `packs.yml` divergentes (aviso), path inexistente (erro); `set` válido grava, `set` inválido não grava, `--dry-run` não grava, `packs add` inexistente recusa, `packs add` em contexto só com `packs.yml` edita o `packs.yml`, `context add` copia esqueleto sem sobrescrever. `HOME`/registry temporário (padrão de `test_context_bind.py`).
- bash (`tests/hooks/`): hook com `PATH` sem `python3` (e, em outro caso, sem `fnm`) → JSON válido + linha de aviso + exit 0; com tudo presente → saída sem aviso.

## 6. Deixado para o builder

- Formato exato da tabela de saída e do JSON do `check`.
- Sintaxe final dos subcomandos do CLI (desde que cubra 4.3).
- Texto exato das referências curtas nas skills.
- Mecânica do timeout do preflight no hook.
