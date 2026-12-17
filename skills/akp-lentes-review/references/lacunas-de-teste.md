# Lente: lacunas de teste

Adaptado de affaan-m/ECC@9e53ece (agents/pr-test-analyzer.md e
tdd-guide.md), licença MIT. Sem meta de cobertura: o critério é o
comportamento mudado.

## Passo a passo
1. Liste o que mudou de comportamento (função, ramo, contrato, tela).
2. Para cada item, ache o teste que falharia se a mudança fosse desfeita.
   Teste rápido de mutação: remova ou inverta a linha e pergunte qual teste fica vermelho.
3. Cheque os caminhos de erro e borda do item: entrada vazia, status 4xx/5xx,
   timeout, lista vazia, valor limite, data relativa a hoje.
4. Cheque a qualidade: asserção sobre resultado, não só "não lançou"; mock que
   não esconde o que se quer provar (mockar o tradutor ou a lib que é a causa
   do risco anula o teste).

## Severidade da lacuna
| Lacuna | Severidade |
|---|---|
| comportamento que o card entrega sem teste, ou teste que passaria com a mudança desfeita | obrigatório |
| caminho de erro ou borda com gatilho real sem teste | obrigatório se já há defeito; senão Consider |
| teste desejável num caminho já protegido ou trivial | Consider ou Nit |

## Sinais de teste frágil (flaky)
- data fixa que envelhece (fixture "no futuro" que vira passado), `Date.now()` sem relógio controlado;
- espera por tempo (`sleep`) em vez de esperar o estado;
- ordem entre testes, estado global, rede real.
Correção: relógio fixo, espera por condição, isolamento.

## Para o QA
O mesmo mapa (comportamento → teste) vira a lista de casos a executar; o que
não tem teste automático entra no roteiro manual com o passo e o resultado esperado.
