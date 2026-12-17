# Lente: TypeScript / Node (BFF, Payload CMS)

Adaptado de affaan-m/ECC@9e53ece (agents/typescript-reviewer.md), licença MIT.

Quando abrir: o diff toca .ts/.js de servidor (BFF, rotas, handlers, collections/hooks/endpoints do Payload), tsconfig.json ou package.json. Para .tsx/.jsx, abra também a lente react-next.

## Correção e tipos
- `any`, `as X` ou `value!` sobre dado externo (body, resposta de API, `JSON.parse`): o tipo mente, o campo ausente vira `undefined` e quebra lá na frente. Obrigatório quando o dado vem de fora; senão Consider.
- `JSON.parse` em entrada externa sem try/catch: payload inválido derruba o handler com 500. Obrigatório.
- `catch {}` vazio ou que devolve sucesso: o cliente recebe 200 com dado errado. Obrigatório.
- `throw "mensagem"`: perde stack, e `instanceof Error` no tratador global falha. Consider.
- tsconfig afrouxado (`strict: false`, `noImplicitAny: false`, `skipLibCheck` novo para calar erro): esconde bug em todo o projeto. Obrigatório.
- `process.env.X` usado sem validação no boot: em ambiente sem a variável, o serviço sobe e falha na primeira requisição. Obrigatório.
- `==` comparando valores de tipos diferentes (`"0" == 0`, `null == undefined`) em regra de negócio. Consider.

## Assíncrono
- Promise sem `await` nem `.catch()` (floating): rejeição vira `unhandledRejection` e, no Node atual, derruba o processo. Obrigatório.
- `array.forEach(async ...)`: não espera; a resposta sai antes do trabalho e erros se perdem. Obrigatório.
- `await` em loop para chamadas independentes: latência soma; em BFF que agrega N serviços, estoura o timeout. Consider. Mas `Promise.all` sem limite contra API externa pode tomar rate limit: Consider limitar a concorrência.
- `Promise.all` onde uma falha não deveria cancelar o resto: use `allSettled`. Consider.
- Chamada HTTP a outro serviço sem timeout/AbortSignal: dependência lenta prende o BFF. Obrigatório.

## Estado e Node
- Variável mutável de módulo guardando dado de requisição ou usuário: vaza entre requisições concorrentes. Critical.
- Cache em memória sem limite ou TTL: cresce até OOM. Obrigatório.
- `fs.*Sync`, `crypto.*Sync` ou CPU pesado em handler: bloqueia o event loop para todos. Obrigatório.
- Mistura de `require()` com ESM sem intenção: quebra no build ou no runtime. Consider.

## Payload CMS
- Local API com `overrideAccess` (padrão true) chamada a partir de requisição do usuário: ignora as regras de access control. Critical se expõe ou altera dado de outro usuário.
- Collection ou campo novo sem `access` definido, ou `read: () => true` em dado sensível. Obrigatório.
- Hook (`beforeChange`/`afterChange`) que chama `payload.update` na mesma collection sem guarda: loop infinito. Obrigatório.
- Operação Local API dentro de hook sem passar `req`: sai da transação do Payload; erro no meio deixa dado parcial. Obrigatório.

## Segurança
- `eval`, `new Function`, `vm` com entrada externa: execução remota. Critical.
- Entrada em `child_process.exec`: command injection. Prefira `execFile`/`spawn` com lista fixa. Critical.
- Concatenação em SQL ou objeto de filtro vindo do body direto para Mongo (`{ $where }`, `{ $ne }`): injection. Critical.
- `path.join` com entrada do usuário sem `path.resolve` + checagem de prefixo: path traversal. Critical.
- Merge profundo de objeto não confiável (`__proto__`, `constructor`): prototype pollution. Obrigatório.
- Body sem validação de schema (zod, joi etc.) na fronteira. Obrigatório.
- BFF que repassa o body inteiro ao serviço interno: o cliente injeta campos (ex.: `role`, `price`). Obrigatório.
- CORS com `origin: true`/`*` junto de `credentials: true`. Critical.
- Segredo no código: Critical. Reporte só arquivo:linha e o tipo, nunca o valor.
- Log de token, header Authorization ou dado pessoal. Obrigatório.

## Desempenho
- Chamada a banco/API dentro de loop: N+1. Obrigatório em caminho quente.
- Consulta sem limite/paginação em endpoint público. Obrigatório.

## Testes
- Regra nova de acesso, validação ou tratamento de erro sem teste do caso negativo. Obrigatório.

## Falsos positivos comuns
- `var`, `console.log`, número mágico, falta de tipo de retorno explícito, naming: estilo.
- `any` em teste, mock ou tipo de lib sem tipagem, desde que não vaze para o código de produção.
- `await` em loop quando a ordem importa ou quando há limite de taxa.
- `as const`, `satisfies` e cast após validação por schema: corretos.
- `overrideAccess` em seed, migração ou job interno sem usuário.
