# Post-mortems de bugfix-tdd

Cada ciclo **com correção, mitigação ou instrumentação** grava um ficheiro aqui.
A skill não fecha sem isto.

## Nome do projeto

Slug estável, não o título do ticket. Exemplos: `cerc`, `seagende`, `akp`.

Ordem de resolução (skill): overlay `project:` → contexto AKP → basename do
repo → **perguntar**. Não inventar.

## Path

```
docs/bugfix-postmortems/<projeto>/YYYY-MM-DD-HH-mm-<slug>.md
```

Fuso: America/Sao_Paulo. Modelo: `skills/bugfix-tdd/templates/postmortem.md`.

Não colar secrets, PII, tokens, cookies, `code` OAuth.

Isto **não** substitui CHANGELOG do módulo de produto nem o corpus
`~/projects/context/<nome>/`. É memória do engine: o que corrigimos e porquê.
