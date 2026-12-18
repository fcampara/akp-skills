# Playbook — arquivo de produto (aba Produto)

Como o `akp-analyse` traduz uma análise técnica para quem não programa.
Molde do arquivo: `skills/akp-analyse/produto-template.md` (`render.py --skill produto`).
Contrato: `akp-knowledge/contracts/frontmatter.md` § Produto (`type: product`).
Gravar em `{context_root}/docs/produto/<slug>.md`, um por serviço.

## 1. Como o passo faz a tradução

1. **Ler, não pesquisar.** Fonte = `analyses/<app>.md` e a ficha `services/<slug>.md`
   já escritas. Não abrir código novo. Faltou um fato → corrigir a análise antes.
2. **Bloco a bloco**, pela tabela "De onde sai cada bloco" do molde.
3. **Uma regra por comportamento observado** na análise (fluxos, validações,
   mensagens que o usuário vê, o que muda por marca, canal ou perfil).
4. **Herdar a confiança da fonte** (🟢 confirmado no código, 🟡 inferido,
   🔴 não encontrado). Nunca subir: o que a análise marca como Inferido fica 🟡.
5. **Tudo `Inferido`** na coluna Validação. `validado_por` e `validado_em` vazios.
6. **Conferir**: `validate_knowledge.py` sem erro `produto-*`;
   `lint_knowledge.py --app <app>` sem `produto-jargao` e `produto-confianca-sobe`.

## 2. O que é uma "regra"

Uma frase **"Quando <situação>, <resultado que alguém vê ou recebe>"**, com evidência.

| É regra | Não é regra (vai para…) |
|---|---|
| Quando a pessoa entra pelo endereço da marca B, vê o site da marca B. | "A marca B existe para atingir outro público." → intenção: **Dúvida** |
| Quando o pedido não tem itens, ele não é registrado. | "Usa fila para avisar outras áreas." → como funciona por dentro: **análise** |
| Quando o pagamento é recusado, a pessoa volta para a tela de pagamento. | "Deveria mostrar o motivo da recusa." → opinião: **Dúvida** |

- **Evidência obrigatória**: `arquivo:linha`, `arquivo:função` ou `analysis:<app>#<seção>`.
  Sem evidência não é regra: vira Dúvida.
- **Uma regra por linha**, no máximo 2 frases. Lista = várias regras.
- **ID estável**: `R<SLUG>-NN`; não renumerar; regra que deixou de valer fica `Obsoleta`.
- Regra igual em 2 ou mais serviços do mesmo domínio: promover para "Regras do
  domínio" no `README.md` do domínio (lint `produto-regra-repetida`).

## 3. O que é uma "dúvida"

Pergunta que **só produto responde** e que muda o que o cliente vê ou recebe.

- Vem do apêndice "Lacunas / perguntas" da análise, **filtrado para negócio**.
  Lacuna de infraestrutura (versão, ambiente, porta) fica na análise.
- Formato: pergunta direta + "Por que importa" (o efeito para o cliente) + Origem.
- Intenção ("por que o negócio quer isso?") é sempre Dúvida, nunca regra.
- ID `D<SLUG>-NN`, estável.

## 4. Linguagem

1. Português simples, frases curtas, voz ativa. Leitor nunca abriu o código.
2. **Sem jargão** fora da coluna Evidência. Lista em `profile.yml` → `produto.jargao`
   (lint `produto-jargao`). Caminho de arquivo e nome de função só na Evidência.
3. Sem nome de pessoa nas regras. Responsável de produto só em `validado_por`.
4. Número só com fonte. Não achou: "Não encontrado" e abre Dúvida.
5. **Sem dado sensível**: nenhum token, chave, valor de cookie ou URL com
   credencial (erro `produto-segredo`).

### Glossário de jargão (troca sugerida)

| Termo | Escrever |
|---|---|
| BFF | serviço que prepara os dados da tela |
| endpoint | endereço do serviço |
| payload | dados enviados |
| header, cookie | informação que vai junto com o pedido do navegador |
| flag, toggle | chave que liga ou desliga |
| ConfigMap | configuração do ambiente |
| deploy | publicação de uma versão |
| namespace | área do ambiente |
| submodule, workspace | parte do código |
| proxy | serviço que repassa os pedidos |
| SSR | página montada antes de chegar ao navegador |
| hash | código de conferência |
| TTL | tempo que a informação fica guardada |
| enum | lista fechada de opções |

## 5. Exemplos

**Ruim**

> O BFF chama o endpoint `/orders` com o payload do carrinho e, se a flag
> `orders.v2` estiver on, usa o fluxo novo.

**Bom**

| ID | Regra | Evidência | Confiança | Validação |
|---|---|---|---|---|
| RLOJA-01 | Quando a pessoa fecha o carrinho, o pedido é enviado com os itens escolhidos. | `analysis:loja#fluxos` | 🟢 | Inferido |
| RLOJA-02 | Existe uma chave que liga ou desliga o novo jeito de fechar o pedido. | `analysis:loja#configuracao` (flag `orders.v2`) | 🟡 | Inferido |

E a Dúvida: "O que o cliente vê de diferente quando a chave de RLOJA-02 está ligada?"

## 6. Validação e reanálise

- Só pessoa de produto troca `Inferido` por `Confirmado` (ou `Corrigido`, reescrevendo
  a regra) e preenche `validado_por`/`validado_em`. Agente e dev nunca fazem isso sozinhos.
- Reanálise nunca reescreve linha `Confirmado`/`Corrigido`: diferença vira linha
  `pendente` em `## Divergências da reanálise`; regra sumida não é apagada.
- Reanálise atualiza `analyzed_commit`, `analyzed_ref` e `updated`; nunca `validado_*`.
