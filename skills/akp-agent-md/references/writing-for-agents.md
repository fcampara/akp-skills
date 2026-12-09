<!--
  Vendored & distilled reference (Progressive Disclosure — não é um SKILL.md global).
  Source: https://www.skills.sh/mattpocock/skills/writing-for-agents
  Carregado sob demanda na redação/validação de AGENTS.md pelo akp-agent-md.
-->

# Writing for Agents (referência de redação)

Guia curto para produzir `AGENTS.md` / `AGENT.md` enxutos, determinísticos e
com baixo custo de contexto.

## 1. Ponteiros de contexto (*Context Pointers*)

Um ponteiro de contexto é uma linha que aponta para material fora do arquivo
(outro repo, doc, pasta ou comando) **junto com a condição exata** de quando
segui-lo.

- **Quem decide se o agente abre o alvo é o texto do ponteiro**, não o alvo.
  Se algo obrigatório é ignorado, afie a condição do ponteiro antes de copiar o
  conteúdo inline.
- **Coloque o gatilho no início da frase** ("Antes de alterar filas, ler...").
- **Um gatilho por caso distinto:** elimine sinônimos que repetem a mesma
  condição.
- **Não repita no ponteiro o que o arquivo alvo já explica.**

## 2. Orçamento de dois níveis (*Always-loaded* vs *On-demand*)

`AGENTS.md` é **always-loaded** (paga tokens em toda conversa naquele repo).
Cada linha precisa justificar seu custo contínuo:

- **Fica no `AGENTS.md`:** o que evita erro caro em qualquer tarefa (fluxo,
  repos relacionados, comandos reais, env vars obrigatórias, gotchas não-óbvios).
- **Fica fora (via ponteiro):** detalhes longos, listas de arquivos, exemplos
  extensos ou procedimentos raros.
- **Corte impiedoso:** remover tudo que o agente descobre sozinho em 1 leitura
  do manifesto ou da árvore de pastas.

## 3. Previsibilidade (menos variância entre execuções)

- Prefira **regras verificáveis** ("rodar `pnpm test` antes de commitar") a
  conselhos vagos ("mantenha boa cobertura").
- Separe claramente **invariantes** (nunca violar) de **preferências** (default).
- Se uma seção não tem evidência no repo, **omita a seção** — capítulos vazios
  ou genéricos diluem a atenção do modelo.
