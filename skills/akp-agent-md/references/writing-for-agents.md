<!--
  Vendored & distilled reference (Progressive Disclosure — não é um SKILL.md global).
  Source: https://github.com/mattpocock/skills/tree/61703f8/skills/productivity/writing-for-agents/SKILL.md
  Pinned commit: 61703f8 (2026-12-17: + seção 4, critério de pronto, positivo, cópia velha)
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

## 4. Passos que terminam e regras que não envelhecem

- **Todo passo termina num critério de pronto** que o agente consegue checar
  ("cada model alterado listado", não "entender o impacto"). Critério vago faz o
  agente encerrar cedo; afie o critério antes de dividir o passo.
- **Escreva o comportamento esperado** ("comentário de uma linha"). Proibição
  põe o comportamento proibido em foco; use "nunca" só como trava que não tem
  forma positiva, e junto com o que fazer no lugar.
- **Repetir o ambiente é cópia que envelhece:** script do `package.json`,
  config, árvore de pastas e `--help` o agente lê na fonte. Registre só o que
  não se acha olhando: convenção não escrita, o porquê de uma escolha, a
  pegadinha que nenhuma config mostra.
