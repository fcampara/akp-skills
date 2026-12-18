---
name: akp-build-triage
description: >-
  Triagem de build ou pipeline vermelho: classifica o erro, aplica a menor
  correção que faz o build passar, sem refatorar, e para depois de 3 tentativas
  no mesmo erro. Tabelas para TypeScript/Next, Java (Maven/Gradle/Spring) e Go.
  Use quando o build, o type-check, o lint ou o job de CI falhar. Não serve para
  bug de comportamento (diagnosing-bugs / bugfix).
forked_from: affaan-m/ECC@9e53ece
---

# AKP: triagem de build

Adaptado de affaan-m/ECC@9e53ece (agents/build-error-resolver.md,
java-build-resolver.md, go-build-resolver.md, react-build-resolver.md),
licença MIT. Cortado: limpeza nuclear de `node_modules` e lockfile como
primeiro passo, e o agente commitar sozinho.

## Passos
1. **Junte todos os erros** de uma vez (type-check completo, não só o primeiro).
2. **Classifique** cada um: tipo, import ou módulo, dependência ou versão,
   config, ambiente (credencial, rede, runner), teste. Ambiente não se corrige
   no código: devolva a quem cuida do runner ou da credencial.
3. **Menor correção**, um erro por vez, e rode de novo o mesmo comando.
4. **Pare em 3**: o mesmo erro falhou 3 vezes depois de correções diferentes?
   Pare, escreva o que tentou e a hipótese, e peça ajuda. Não troque de
   abordagem às cegas.
5. Cache: limpe só o cache do build (`.next`, `target`, cache do Go) e só com
   indício de cache velho.gi Apagar `node_modules` e o lockfile muda versões: é
   mudança de dependência, não correção de build.

## Faça / não faça
- Faça: anotação de tipo, checagem de null, import certo, dependência que falta, config.
- Não faça: refatorar, renomear, mudar lógica (salvo se o erro é a lógica),
  otimizar, subir versão de lib "de quebra", desligar regra de lint ou teste
  para passar.

## TypeScript / Next
| Erro | Menor correção |
|---|---|
| `Cannot find module` | caminho do import, `paths` do tsconfig, dependência no package.json |
| `Type 'X' is not assignable to 'Y'` | converter ou corrigir o tipo na origem; `as` só com justificativa |
| `Object is possibly 'undefined'` | guarda explícita; `!` só se a invariante está provada ali |
| `'use client'` ausente ou import de servidor no client | marcar a fronteira; mover o código de servidor |
| erro de hidratação no build | valor que muda entre servidor e client (data, aleatório, `window`) |
| `Hook called conditionally` | hooks no topo do componente |

## Java (Maven / Gradle / Spring)
| Erro | Menor correção |
|---|---|
| `cannot find symbol` / `package does not exist` | dependência ou versão no pom/gradle, import |
| conflito de versão (`NoSuchMethodError`, `ClassNotFoundException` no teste) | ver a árvore de dependências e fixar a versão que o código usa |
| `UnsatisfiedDependencyException` / bean ausente | `@Component`/`@Bean`, scan de pacote, perfil ativo |
| falha de contexto no teste | config de teste, perfil, propriedade que falta |
| versão do Java | `release`/`source` do compilador igual à do runner |

## Go
| Erro | Menor correção |
|---|---|
| `undefined:` / `imported and not used` | import, nome exportado (maiúscula) |
| `go.sum` / `missing go.sum entry` | `go mod tidy` e revisar o diff do go.mod |
| `cannot use X as Y` | conversão explícita ou interface certa |
| ciclo de import | mover o tipo comum para um pacote próprio |
| `go vet` | corrigir o apontado (printf, cópia de lock, loop var) |

## Saída
Erro original (trecho), categoria, correção aplicada, comando que passou. Se parou em 3: as tentativas e a hipótese.
