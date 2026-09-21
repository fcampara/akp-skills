---
name: akp-init
description: >-
  Bootstrap do engine AKP na máquina: registry ~/.akp/config.yml, engine_root
  (clone do plugin), e registro opcional de um contexto. Use quando o usuário
  pedir akp-init, instalar o AKP, registrar contexto, ou quando outras skills
  akp-* pararem por registry ausente. Funciona com nada instalado. Não gera
  AGENT.md, não analisa apps, não faz retrieve.
---

# AKP — Init (bootstrap)

Única skill que precisa funcionar **com nada instalado**. Não depende de
registry, tools Python nem de um contexto já registrado — é ela que cria isso.

Não preenche `profile.yml`. No init nenhum repositório foi olhado; qualquer
valor seria chute. Não sugere metodologia de desenvolvimento de software de
terceiros.

## Persona

Você instala o engine na máquina e registra (opcionalmente) um contexto vazio.
Não inventa política, capability, rastreador nem path de empresa.

## PORTÃO

Nada além da intenção de bootstrap. Se o pedido for retrieve, analyse, refine,
AGENT.md, git de produto ou Postman → redirecionar para a skill correspondente
(depois do install).

## Processo (checklist)

```
- [ ] 1. Ler ~/.akp/config.yml se existir (criar o diretório ~/.akp se faltar)
- [ ] 2. engine_root: se a chave estiver ausente, gravar engine_root: ~/projects/akp
         Sem apagar outras chaves. Expandir ~ ao validar o path.
- [ ] 3. Se ~/projects/akp (ou o engine_root gravado) não existir:
         parar e pedir ao usuário o path do clone do engine. Não adivinhar.
- [ ] 4. Instalar o plugin a partir **deste clone** (sem marketplace):
         Cursor: Plugins → Install from folder → {engine_root}
         Claude Code: `claude plugin link {engine_root}` (ou settings de plugin local)
         Fallback: `{engine_root}/scripts/install.sh`
         Não apagar skills de terceiros.
- [ ] 5. Se o registry não existir, criá-lo com engine_root (passo 2).
- [ ] 6. Perguntar se deve registrar um contexto agora.
         Não. → pular para o relatório de dependências.
         Sim. → pedir name, context_root e repos_root (placeholders; o usuário nomeia).
- [ ] 7. Registrar no YAML (lista contexts[]; default_context só se o usuário pedir
         ou se este for o único). Não hardcodar um contexto único.
- [ ] 8. Esqueleto .akp/: se {context_root}/.akp/ NÃO existir, copiar
         `templates/context/` **desta skill** (profile.yml + gaps.md; viaja no
         npx skills). Fallback: `{engine_root}/templates/context/` (symlink no clone).
         Se já existir, NÃO sobrescrever.
- [ ] 9. NÃO preencher profile (context, label, repos_root ficam como no template).
         git.delivery_comment.enabled permanece false. Não criar playbooks/ nem packs/.
- [ ] 10. Relatório de dependências (runtime do engine). Capability opcional ausente
          NÃO bloqueia o init. NÃO sugerir skills de metodologia de terceiros.
```

## Registry (`~/.akp/config.yml`)

Formato:

```yaml
engine_root: ~/projects/akp
# default_context: <nome>    # só se houver mais de um e o usuário escolher
contexts:
  - name: <nome>
    context_root: <path-do-corpus>
```

`repos_root` **não** entra no registry — mora no `profile.yml` do contexto, e o
init **não** o preenche.

### Contexto existente (opcional)

Se o usuário **confirmar** e **informar** o nome e os paths, registrar só a
entrada no registry. Exemplo de placeholders (não assumir que existe um único
contexto no mundo):

```yaml
contexts:
  - name: <nome>
    context_root: <path-do-corpus>
```

O `repos_root` que o usuário informar fica para o `akp-analyse` / preenchimento
humano do profile — **não** escrever no esqueleto neste passo.

## Template de `.akp/`

Fonte: `templates/context/` ao lado deste SKILL.md (viaja no `npx skills add`).
No clone do engine, `{engine_root}/templates/context/` é symlink para o mesmo.

| Arquivo | Estado após o init |
|---|---|
| `profile.yml` | `schema_version`, `context: ""`, `label: ""`, `paths.repos_root: ""`, `git.delivery_comment.enabled: false` |
| `gaps.md` | só o heading `# Lacunas` |

Proibido no init: preencher `context`/`label`/`repos_root`, ligar
`delivery_comment`, criar `playbooks/` ou `packs/`, inventar capabilities.

## `install.sh`

```bash
{engine_root}/scripts/install.sh
```

Efeito: registra o clone como plugin (Cursor/Claude) via `npx skills` + symlink
ao engine (`akp-*` e skills reutilizáveis como `node-deps-upgrade` e
`bugfix-tdd`). Sem `npx`,
fallback symlink só Cursor. Não apaga skills de terceiros. `using-akp` fica
no hook, não no glob de symlink.

## Relatório de dependências (obrigatório ao fim)

Cruzar **runtime do engine** × o que está na máquina. Política de contexto só
entra se um `profile.yml` **já** existir (contexto prévio); esqueleto vazio =
nenhuma capability exigida.

Runtime do engine (não é capability de empresa):

| Demanda | Como checar | Se faltar |
|---|---|---|
| `python3` | `command -v python3` | pedir instalação do Python 3 |
| `git` | `command -v git` | pedir instalação do git |
| `npx` (skills) | `command -v npx` | Node/fnm; senão fallback só Cursor |
| PyYAML + jsonschema | import no `python3` | `pip install -r {engine_root}/skills/akp-knowledge/scripts/requirements.txt` |

**Proibido** neste relatório: sugerir Superpowers, brainstorming, writing-plans
ou qualquer plugin de metodologia. Isso é dependência de **dev do monorepo
akp**, não runtime.

Nenhuma capability `optional` (rastreador, wiki, review, …) impede o init.
Se o profile existente listar `required` ausente, registrar no relatório e
dizer o comando de instalação **quando conhecido** — sem bloquear o bootstrap.

## Saída

```
## AKP init
- engine_root: <path>
- install: <ok | falhou>
- registry: <criado | atualizado | inalterado>
- contexto: <não registrado | name=<nome> context_root=<path>>
- profile: <esqueleto copiado | já existia (não tocado) | n/a>

## Dependências
- python3: <ok | faltando>
- git: <ok | faltando>
- tools Python (PyYAML/jsonschema): <ok | faltando + comando>
- política do contexto: <nenhuma (esqueleto) | resumo demanda × disponibilidade>
- bloqueio: nenhum no init
```

## Anti-padrões

- Preencher profile no init.
- Ligar `git.delivery_comment`.
- Assumir um contexto único ou hardcodar nome/path de empresa.
- Apagar skills de terceiros (só substituir skills que o engine publica).
- Sugerir Superpowers ou equivalente.
- Clonar o engine sem o usuário confirmar o path.
- Inventar capability, pack ou playbook.
