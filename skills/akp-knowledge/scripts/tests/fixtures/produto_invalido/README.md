# Fixtures negativas — arquivo de produto

Contexto fictício. Cada arquivo é `mini_docs/produto/alpha.md` com **um** defeito
(o nome diz o código `produto-<nome>`). Os testes copiam `mini_docs` para
`<tmp>/docs` e gravam a fixture em `docs/produto/alpha.md` (exceções no próprio
arquivo: `sem-ficha` → `beta.md`, `lint-regra-repetida-gamma` → `gamma.md`).

- `produto-segredo`: o texto é gerado em tempo de teste com valor aleatório
  (`uuid`), para não guardar nada parecido com credencial no repositório.
- `produto-defasado`, `produto-confianca-sobe` e `produto-sem-arquivo` precisam de
  `analyses/alpha.md`, também criada em tempo de teste.
