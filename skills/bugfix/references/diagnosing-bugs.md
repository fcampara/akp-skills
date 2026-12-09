<!--
  Vendored reference (Progressive Disclosure — não é um SKILL.md global).
  Source: https://github.com/mattpocock/skills/blob/main/skills/engineering/diagnosing-bugs/SKILL.md
  Carregado sob demanda na Fase 1 / 1.5–1.6 do bugfix.
-->

# Diagnosing Bugs (referência Fase 1 / 1.5–1.6)

Disciplina para bugs difíceis e regressões de performance. Pular fases apenas
com justificativa explícita.

## Redação de segredos (obrigatório)

Ao exibir comandos, outputs ou artefatos capturados, **redigir todo secret
antes** (substituir por `<REDACTED>`). Construir loops usando variáveis de
ambiente para manter credenciais fora do output. Em artefatos capturados (HAR,
logs), citar apenas as linhas que carregam o sinal. Se o output redigido não
bastar para diagnosticar, avisar e pedir ao usuário.

## 1. Construir um loop de feedback (antes de teorizar)

Se existe um sinal **rápido e determinístico** que fica vermelho *neste* bug,
todo o resto é mecânico. Não pular para hipóteses lendo código sem antes ter um
comando que reproduza o sintoma.

Formas de construir o loop (ordem de preferência):

1. **Teste falhando** no *seam* que alcança o bug (unit, integração, E2E).
2. **Script `curl` / HTTP** contra servidor de dev.
3. **Invocação CLI** com fixture comparando stdout com esperado.
4. **Browser headless** (Playwright/Puppeteer) asserindo DOM/console/network.
5. **Replay de trace capturado** (payload/request/evento salvo em disco).
6. **Harness descartável** isolando o caminho do bug em uma única chamada.
7. **Loop de fuzz/propriedade** (para bugs "às vezes dá errado").
8. **Bisection harness** (`git bisect run`) quando o bug surgiu entre dois estados.
9. **Loop diferencial** (mesma entrada em versão/config antiga vs nova).

**Apertar o loop:** torná-lo rápido (segundos, não minutos), com sinal preciso
(asserir o sintoma exato, não apenas "não crashou") e determinístico (fixar
tempo, seed, filesystem, rede). Para bugs não-determinísticos, aumentar a taxa
de reprodução (rodar 100×, paralelizar, estressar) até ficar depurável.

**Se não for possível construir o loop:** parar, listar o que foi tentado e
pedir ao usuário acesso ao ambiente, artefato capturado redigido ou permissão
para instrumentação temporária.

## 2. Reproduzir e minimizar

Confirmar que o loop reproduz o **sintoma exato** descrito pelo usuário (bug
errado = correção errada). Depois, **minimizar** o cenário cortando entradas,
configurações e passos um por vez até que todo elemento restante seja essencial
(remover qualquer um faz o loop ficar verde).

## 3. Hipóteses ranqueadas (3–5)

Gerar **3 a 5 hipóteses ranqueadas** antes de testar a primeira (evitar
ancoragem na primeira ideia plausível). Cada hipótese precisa ser
**falsificável** com previsão clara:

> "Se `<causa>` for a raiz, então `<teste/mudança>` fará `<efeito observável>`."

Se não houver previsão verificável, descartar ou refinar. Mostrar o ranking ao
usuário antes de instrumentar (ele pode descartar ou reordenar imediatamente).

## 4. Instrumentar com disciplina

Cada sonda deve testar uma previsão específica, **mudando uma variável por
vez**:

- Preferir debugger/REPL ou logs cirúrgicos nas fronteiras que distinguem as
  hipóteses (nunca "logar tudo e dar grep").
- **Marcar todo log de debug com prefixo único**, ex.: `[DEBUG-a4f2]`, para
  garantir limpeza completa com um único grep no fecho.
- **Regressão de performance:** medir baseline primeiro (`performance.now()`,
  profiler, query plan) e depois bissectar — nunca chutar otimização por log.

## 5. Limpeza obrigatória (Fase 3 — Fecho)

- Reexecutar o loop original (não-minimizado) e confirmar que não reproduz mais.
- Remover **todos** os logs `[DEBUG-...]` (conferir via grep) e harnesses
  descartáveis.
- Registrar no diagnóstico/commit qual hipótese se confirmou.
