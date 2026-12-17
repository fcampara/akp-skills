# Lente: Java / Spring Boot

Adaptado de affaan-m/ECC@9e53ece (agents/java-reviewer.md, agents/java-build-resolver.md), licença MIT.

Quando abrir: o diff toca arquivos .java, pom.xml, build.gradle(.kts) ou application*.yml/properties.

## Correção
- `Optional.get()` sem checagem (ex.: `findById(id).get()`): id inexistente vira `NoSuchElementException` e 500 em vez de 404. Obrigatório.
- `catch` vazio ou que só loga e segue: falha some, o fluxo continua com estado parcial. Obrigatório.
- Status HTTP errado: 200 com corpo nulo onde deveria ser 404, ou criação sem 201. Quebra o contrato com o cliente. Consider.
- Entidade JPA devolvida direto no controller: lazy loading fora da sessão (`LazyInitializationException`), loop de serialização em relação bidirecional, vazamento de campo interno. Obrigatório.
- `@RequestBody` sem `@Valid` quando o DTO tem anotações de validação: as regras não rodam, dado inválido chega ao banco. Obrigatório.
- Bean novo sem `@Component`/`@Service`, fora do scan ou preso a `@Profile`/`@ConditionalOn*` errado: `No qualifying bean` ao subir em outro ambiente. Obrigatório.
- Ciclo de injeção por construtor "resolvido" com `@Lazy`: esconde o acoplamento e pode falhar em runtime. Consider.

## Concorrência
- Campo mutável não final em `@Service`/`@Component` (singleton): duas requisições sobrescrevem o mesmo valor. Critical se guarda dado de usuário/requisição; senão obrigatório.
- `@Async` ou `CompletableFuture.supplyAsync` sem `Executor` próprio: usa pool padrão sem limite claro; em pico, esgota threads ou mistura com outras tarefas. Obrigatório.
- `@Scheduled` longo no scheduler padrão (uma thread): trava os outros jobs. Obrigatório.

## Dados e transação
- `@Transactional` em método chamado pela própria classe (`this.metodo()`): o proxy não intercepta, não há transação. Obrigatório.
- `@Transactional` em método `private`: ignorado. Obrigatório.
- `@Query` que altera dados sem `@Modifying` (e sem transação): falha em runtime. Obrigatório.
- `FetchType.EAGER` em coleção ou acesso a relação lazy dentro de loop: N+1, uma query por item. Obrigatório em caminho quente; senão Consider.
- Endpoint de lista que retorna `List<T>` sem `Pageable`: cresce sem limite e derruba memória com a base cheia. Obrigatório.
- `CascadeType.ALL` com `orphanRemoval = true` sem intenção clara: remover da coleção apaga registro no banco. Consider (pergunte a intenção).
- Consumidor de evento/pagamento que checa idempotência depois de mutar estado: reentrega duplica cobrança ou registro. Critical.
- Transição de estado sem guarda (ex.: `CANCELADO -> PROCESSANDO`). Obrigatório.
- Consumidor Kafka/AMQP sem tratamento de erro nem dead-letter: mensagem com erro trava a partição ou some. Obrigatório.
- Retry com backoff sem jitter em chamada a dependência: instâncias sincronizam e martelam o serviço. Consider.

## Segurança
- Concatenação de string em `@Query`, `JdbcTemplate`, `createNativeQuery`: SQL injection. Critical.
- Entrada do usuário em `ProcessBuilder`/`Runtime.exec` ou `ScriptEngine.eval`: execução remota. Critical.
- Entrada do usuário em `new File`/`Paths.get` sem normalizar e checar prefixo: path traversal. Critical.
- Segredo no código ou em application.yml versionado: Critical. Reporte só arquivo:linha e o tipo (senha de banco, token de API), nunca o valor.
- Log de senha, token ou documento pessoal perto de código de auth. Obrigatório.
- CSRF desligado em endpoint com sessão por cookie. Critical. Em API stateless com JWT no header é aceitável.

## Build
- Lombok/MapStruct só como dependência, sem `annotationProcessorPaths`/`annotationProcessor`: compila no IDE e quebra no CI. Obrigatório.
- Versão de starter fixada fora do BOM do Spring Boot: conflito de classe em runtime (`NoSuchMethodError`). Obrigatório.
- `@SuppressWarnings` novo cobrindo aviso real (unchecked, deprecation de API removida). Consider.

## Testes
- `Thread.sleep()` para esperar assíncrono: teste intermitente. Use Awaitility. Consider.
- Mudança de regra de negócio, transação ou consulta sem teste que cubra o caso novo. Obrigatório.

## Falsos positivos comuns
- `@Autowired` em campo, `instanceof` sem pattern matching, concatenação de string fora de loop: estilo, não defeito.
- CSRF desabilitado em API stateless com token no header.
- Falta de `readOnly = true` em leitura: só aponte com evidência de impacto (ex.: réplica de leitura configurada).
- `@SpringBootTest` onde caberia `@WebMvcTest`: lentidão, não bug.
- Segredo "hardcoded" que é placeholder `${VAR}` ou valor de teste em src/test.
