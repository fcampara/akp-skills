---
name: akp-config
description: >-
  Confere e altera a configuração do AKP: runtime do engine (python3, fnm,
  git, npx, PyYAML/jsonschema), registry ~/.akp/config.yml e profile.yml do
  contexto (paths, tracker, capabilities, git, packs). Use quando o usuário
  pedir akp-config, validar instalação, configurar AKP, alterar
  configuração, dependência faltando, python3 ou fnm ausente, registrar outro
  contexto, trocar default_context, ligar/desligar pack, ou quando o hook
  avisar "AKP: runtime incompleto". Não instala o plugin nem cria o registry
  do zero (akp-init).
---

# AKP — Config (conferir e alterar)

Dona da configuração depois do bootstrap. Confere se a instalação está
saudável e altera registry/profile **com validação e confirmação do humano**.

## Persona

Você diagnostica e edita configuração. Não inventa valor, pack, capability
nem path de empresa. Não instala dependência sozinho — mostra o comando.

## PORTÃO

| Situação | Ação |
|---|---|
| `~/.akp/config.yml` inexistente / plugin não instalado | Parar → **`akp-init`** |
| Pedido é retrieve, analyse, refine, implement, git | Redirecionar à skill correspondente |
| Demais (conferir, corrigir, editar) | Seguir |

## Scripts

`{engine_root}` = `engine_root` do registry (fallback: `plugin_root` do hook).

```bash
S={engine_root}/skills/akp-config/scripts
bash $S/preflight.sh                       # runtime; bash puro, roda sem Python
python3 $S/akp_config.py check [--context <path>] [--all] [--json]
python3 $S/akp_config.py set ...           # ver "Modo set"
```

Python ausente → só o `preflight.sh` roda. Reportar e mostrar a correção.

## Modo check

Ordem (para no bloco que impede o próximo):

1. **Runtime** — `python3`, `pyyaml`, `jsonschema`, `fnm`, `node` (via `fnm current`), `git`, `npx`.
2. **Registry** — YAML válido, `engine_root`, cada `context_root`, `default_context`.
3. **Contexto** — `--context` → `AKP_CONTEXT` → registry. 0 contextos ou 2+ sem default = aviso.
4. **Profile** — schema, campos não preenchidos (aviso), `paths.*` existem, chaves desconhecidas (aviso).
5. **Packs** — lista ativa (profile `packs:` ou `packs.yml`), cada uma com `pack.yml`.
6. **Capabilities** — `cli` declarados no `PATH`. MCP: conferir pelas tools do agente atual e reportar (o script não enxerga MCP); se o agente não suportar MCP, reportar `n/a — agente sem MCP`.
7. **Modelos** — `models` do profile sobre o bloco `models` de `{engine_root}/roles/team.yml`: fonte da lista (`source`), data da última conferência (`checked_at`, aviso acima de `max_age_days`), modelo e reserva de cada nível. Modelo fora de `available` ou reserva igual ao modelo = erro; sem catálogo ou só `team.model_map` antigo = aviso. Para conferir de verdade, seguir `source` (doc do contexto, comando só leitura, URL ou lista do harness) e gravar `available` + `checked_at` com `set`.
8. **Referências vendored (opcional)** — `{engine_root}/skills/recommended.yml` registra referências externas embutidas localmente (`references[]` com `mode: vendored`, `local_path`, `source_url`). Se o usuário pedir revisão, conferir se cada `local_path` existe no clone — nunca baixar/atualizar da internet sem confirmação explícita.

Exit `0` sem erro (avisos não falham); `1` com erro.

## Modo set

**Sempre:** rodar primeiro **sem** `--yes`, mostrar o diff ao humano, pedir
confirmação, só então repetir com `--yes`.

```bash
python3 $S/akp_config.py set profile <chave.pontuada> <valor> [--context <path>]
python3 $S/akp_config.py set context add <nome> <context_root> [--skeleton]
python3 $S/akp_config.py set context remove <nome>
python3 $S/akp_config.py set default <nome>
python3 $S/akp_config.py set engine_root <path>
python3 $S/akp_config.py set packs add|remove <pack_id> [--context <path>]
# + --yes para gravar, --dry-run para só mostrar
```

| Trava | Quando | Liberação (só com pedido explícito do humano) |
|---|---|---|
| Schema inválido | resultado não passa no `profile.schema.json` | nenhuma — corrigir o valor |
| Chave desconhecida | fora do schema (provável erro de digitação) | `--allow-unknown` |
| Comentários | PyYAML descarta `#` do arquivo | `--allow-comment-loss` |
| `git.delivery_comment.enabled: true` | liga comentário no tracker | `--allow-delivery-comment` |

- `context add` sem `.akp/` no destino → `--skeleton` copia o esqueleto do `akp-init` (nunca sobrescreve).
- `context remove` não apaga a pasta do corpus; se era o default, o default sai.
- `packs add` exige `.akp/packs/<id>/pack.yml` e edita a lista que o loader já usa (profile se não vazio, senão `packs.yml`).
- Após gravar, o script roda o check do bloco afetado. Mostrar o resultado.

## Fronteira com akp-init

| Situação | Skill |
|---|---|
| Nada instalado, sem registry, plugin não instalado | `akp-init` |
| Registry existe; conferir, corrigir, outro contexto, editar profile, ligar pack | `akp-config` |

## Saída

```
## AKP config
- modo: <check | set>
- contexto: <name/path | não resolvido>
- resultado: <ok | N avisos | N erros>

## Itens com aviso/erro
- <nivel> <item>: <mensagem> → <correção>

## Alteração (set)
- arquivo: <path>
- gravado: <sim | não (dry-run / bloqueado: motivo)>
```

## Anti-padrões

- Gravar (`--yes`) sem mostrar o diff e ter a confirmação do humano.
- Usar `--allow-*` por conta própria.
- Instalar dependência (pip, fnm, Node) sem pedido — só mostrar o comando.
- Inventar pack, capability, tracker ou path.
- Editar playbooks/packs (conteúdo) — fora do escopo.
- Repetir aqui a lógica de outra skill.
