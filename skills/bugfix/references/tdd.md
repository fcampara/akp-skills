<!--
  Vendored reference (Progressive Disclosure — não é um SKILL.md global).
  Source: https://github.com/mattpocock/skills/tree/61703f8/skills/engineering/tdd/SKILL.md
  Pinned commit: 61703f8 (2026-12-17: + anti-padrão mock drift)
  Carregado sob demanda na Fase 2 do bugfix.
-->

# Test-Driven Development (referência Fase 2)

TDD é o loop **red → green**. Esta referência garante que o loop produza testes
que valham a pena manter: o que é um bom teste, onde os testes vivem (*seams*),
anti-padrões e regras do loop. Consultar **antes e durante** o loop, não depois.

Ao explorar o código, respeitar o vocabulário de domínio do projeto (ex.:
`GLOSSARY.md` / `AGENTS.md` / ADRs da área tocada) para que nomes de testes e
interfaces reflitam o domínio real.

## O que é um bom teste

Testes verificam **comportamento por interfaces públicas**, não detalhes de
implementação. O código interno pode mudar completamente; os testes não devem
quebrar se o comportamento não mudou. Um bom teste lê como especificação
("usuário consegue finalizar checkout com carrinho válido") e sobrevive a
refatorações porque não depende da estrutura interna.

## Seams: onde os testes vivem

Um **seam** é a fronteira pública onde você observa comportamento sem entrar nos
detalhes internos. Testes vivem nos *seams*, nunca contra internos.

**Testar apenas em *seams* previamente acordados.** Antes de escrever qualquer
teste (na Fase 1.7 do `bugfix`), listar os *seams* propostos e confirmar com
o usuário — com 1 linha por *seam* dizendo o que ele captura e o que deixa
escapar. Nenhum teste é escrito em *seam* não confirmado.

## Anti-padrões

- **Acoplado à implementação (*implementation-coupled*):** mockar colaboradores
  internos, testar métodos privados ou validar por canal lateral (ex.: consultar
  o banco direto em vez de usar a interface pública). Sinal claro: o teste quebra
  numa refatoração sem mudança de comportamento.
- **Tautológico (*tautological*):** o assert recalcula o valor esperado da mesma
  forma que o código (`expect(add(a, b)).toBe(a + b)`, constante comparada a ela
  mesma), passando por construção. Valores esperados devem vir de uma fonte
  independente (literal conhecido, exemplo calculado, especificação).
- **Mock que diverge do real (*mock drift*):** o mock de fronteira devolve,
  lança ou grava algo que a dependência real nunca faria, e o teste passa
  contra um comportamento que não existe. O comportamento do mock também vem de
  fonte independente: resposta gravada, docs ou tipos da dependência, teste de
  contrato.
- **Fatiamento horizontal (*horizontal slicing*):** escrever todos os testes em
  lote antes de implementar. Testes em massa verificam comportamento *imaginado*
  e prendem a estrutura antes de entender a implementação. Trabalhar em
  **vertical slices**: 1 teste → 1 implementação → repete (cada teste atua como
  *tracer bullet* que guia o próximo ciclo).

## Regras do loop

- **Red antes de green.** Escrever o teste falhando primeiro; depois apenas o
  mínimo de código para fazê-lo passar. Não antecipar testes futuros nem
  adicionar features especulativas.
- **Um slice por vez.** Um *seam*, um teste, uma implementação mínima por ciclo.
- **Refatoração não entra no loop RED → GREEN.** Fica para a etapa de
  fecho/review (Fase 3 do `bugfix`).
