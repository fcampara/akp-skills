# Template do arquivo de produto — aba Produto do serviço

Template **genérico** da skill `akp-analyse` (passo "Produto", depois da ficha).
Regras de escrita, glossário de jargão e exemplos: playbook
`.akp/playbooks/produto.md` do contexto (este arquivo é o molde).

Gravar em:

`{context_root}/docs/produto/<slug>.md` (`<slug>` = slug da ficha `services/<slug>.md`)

Um arquivo por **serviço**. Lib, banco e tópico não têm. Contrato:
`akp-knowledge/contracts/frontmatter.md` § Produto (`type: product`).

## Regras (obrigatórias)

1. **Fonte = a análise pronta** (`analyses/<app>.md`) e a ficha. Não abrir código
   novo; faltou fato → corrigir a análise primeiro.
2. **Português simples**, para quem nunca abriu o código. Termo técnico só na
   coluna Evidência (lint `produto-jargao`, lista em `profile.yml` `produto.jargao`).
3. **Regra = o que o sistema faz**, no formato "Quando <situação>, <resultado>".
   Intenção do negócio (o porquê) vai para Dúvidas.
4. **Toda regra tem evidência e confiança.** Sem evidência não é regra: vira Dúvida.
5. **Confiança herda a fonte e nunca sobe**: 🟢 confirmado no código, 🟡 inferido,
   🔴 não encontrado (lint `produto-confianca-sobe`).
6. **Tudo nasce `Inferido`.** Nunca marcar `Confirmado`/`Corrigido` nem preencher
   `validado_por`/`validado_em`: só pessoa de produto faz isso.
7. **Sem dado sensível**: nenhum token, chave, valor de cookie ou URL com credencial
   (erro `produto-segredo`). Sem nome de pessoa no texto das regras.
8. **IDs estáveis**: `R<SLUG>-NN` e `D<SLUG>-NN` (`<SLUG>` curto, em maiúsculas).
   Não renumerar; regra que deixou de valer fica `Obsoleta`.
9. **Reanálise** nunca reescreve linha `Confirmado`/`Corrigido`: diferença vira
   linha `pendente` em `## Divergências da reanálise`; regra sumida não é apagada.
10. Títulos H2 **literais e nesta ordem** (o validador e o viewer acham pelo título).

## De onde sai cada bloco

| Bloco | Origem na análise ou ficha |
|---|---|
| O que é | §1 "Objetivo" e "Problema que resolve", reescritos sem jargão |
| Quem usa | §1 "Quem utiliza" |
| O que atende | §7 (um item por fluxo) + "Superfície" da ficha |
| Regras de negócio | §7 (objetivo, entradas, saídas, evidência), §10 quando afeta o usuário, enums e erros que o usuário vê |
| O que não faz | §1 (exceções), "Lacunas" da ficha |
| Dúvidas para produto | Apêndice "Lacunas / perguntas" filtrado para o que é de negócio |
| Validação | Novo; começa `Estado: inferido` |

## Arquivo

```markdown
---
id: product:<slug>
type: product
service: svc:<slug>
domain: <domínio da ficha>
label: "<slug>: produto"
status: active
confidence: inferred
generated_by: akp-analyse
fonte_analise: analysis:<app>
analyzed_commit: <analyzed_commit da análise>
analyzed_ref: <analyzed_ref da análise>
updated: <AAAA-MM-DD>
validado_por: ""
validado_em: ""
sdg_include: false
---

# <slug> (produto)

> Gerado por `akp-analyse` a partir de `analysis:<app>` em <AAAA-MM-DD>.
> Legenda de confiança: 🟢 confirmado no código | 🟡 inferido | 🔴 não encontrado.

## O que é
<1 a 2 frases, sem jargão: o que este serviço entrega a quem usa.>

## Quem usa
- <perfil>: <como usa, em uma frase>

## O que atende
| Jornada ou função | O que a pessoa consegue fazer | Confiança |
|---|---|---|
| <jornada> | <o que a pessoa faz> | 🟡 |

## Regras de negócio
| ID | Regra | Evidência | Confiança | Validação |
|---|---|---|---|---|
| R<SLUG>-01 | Quando <situação>, <resultado visível>. | `analysis:<app>#<seção>` ou `arquivo:função` | 🟡 | Inferido |

## O que não faz
- <o que alguém poderia esperar e este serviço não faz>, <quem faz>.

## Dúvidas para produto
| ID | Pergunta | Por que importa | Origem |
|---|---|---|---|
| D<SLUG>-01 | <pergunta de negócio> | <o que muda para o cliente> | <seção da análise> |

## Validação
- Estado: inferido
- Validado por:
- Validado em:
- Comentários: para confirmar, troque `Inferido` por `Confirmado` (ou `Corrigido` e reescreva a regra) e preencha `validado_por` e `validado_em` no cabeçalho.
```

Reanálise com diferença: incluir, entre Dúvidas e Validação,

```markdown
## Divergências da reanálise
| ID | O que mudou | Estado |
|---|---|---|
| R<SLUG>-01 | <o que o código passou a fazer> | pendente |
```

Depois de gravar: `validate_knowledge.py` sem erro `produto-*` e
`lint_knowledge.py --app <app>` sem `produto-jargao`/`produto-confianca-sobe`.
