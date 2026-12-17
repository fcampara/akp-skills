# Lente: React / Next.js (App Router)

Adaptado de affaan-m/ECC@9e53ece (agents/react-reviewer.md, agents/a11y-architect.md), licença MIT.

Quando abrir: o diff toca .tsx/.jsx, arquivos em app/ (page, layout, route, actions), middleware.ts, next.config.* ou componentes da lib própria. Para lógica de servidor em .ts, abra também a lente typescript-node.

## Fronteira server/client
- Arquivo `'use client'` importando módulo de servidor (cliente de banco, SDK com credencial, arquivo que lê `process.env` privado, `server-only`): o código e às vezes o segredo vão para o bundle do navegador, ou o build quebra. Critical se leva segredo; senão obrigatório.
- `'use client'` no topo de um componente que importa uma árvore grande: tudo abaixo vira client, bundle cresce e perde o fetch no servidor. Consider.
- Server Component passando objeto inteiro (usuário com hash, token, campos internos) como prop para Client Component: tudo é serializado no HTML. Critical se contém dado sensível.
- Hook, `window`, `document` ou handler `onClick` em arquivo sem `'use client'`: erro no build/render. Obrigatório.
- Prop não serializável (função, classe, Date em versões antigas) de Server para Client Component: erro em runtime. Obrigatório.

## Server Actions e rotas
- `'use server'` sem checar sessão e permissão dentro da própria action: a action é um endpoint POST público, qualquer um chama com o id que quiser. Critical.
- Action ou route handler sem validar entrada por schema: `FormData` e argumentos vêm do cliente, inclusive id e preço. Obrigatório.
- Checagem de auth só no middleware ou só escondendo o botão na UI: a action e o route handler continuam acessíveis direto. Critical.
- `fetch`/consulta com dado do usuário em rota cacheada (estática ou `revalidate`) sem `cookies()`/`no-store`: um usuário vê dado do outro. Critical.

## Segurança no client
- Segredo em `NEXT_PUBLIC_*`: vai inline no bundle e qualquer um lê. Critical. Reporte só arquivo:linha e o tipo, nunca o valor.
- `dangerouslySetInnerHTML` com conteúdo de usuário ou CMS sem sanitizar (DOMPurify ou equivalente) no mesmo ponto: XSS. Critical.
- `href`/`src` com URL vinda do usuário ou CMS sem validar o esquema: `javascript:` executa ao clicar. Critical.
- Token de sessão em `localStorage`/`sessionStorage`: qualquer XSS rouba. Use cookie httpOnly. Critical.
- `target="_blank"` em link externo com `rel` sem `noopener` (navegadores antigos). Consider.

## Hidratação
- `Date.now()`, `new Date()` formatado, `Math.random()`, `crypto.randomUUID()`, `window`/`localStorage`/`navigator` lidos durante o render: servidor e client geram HTML diferente, erro de hidratação e UI pulando. Obrigatório. Corrija com `useEffect`, `useId` ou valor vindo do servidor.
- Formatação de data/número sem fuso e locale fixos: servidor em UTC, navegador em -03:00. Obrigatório.
- `suppressHydrationWarning` novo para calar um mismatch real. Obrigatório.
- HTML inválido (`<div>` dentro de `<p>`, `<a>` dentro de `<a>`): o navegador reescreve e a hidratação quebra. Obrigatório.

## Hooks
- Hook condicional, em loop ou depois de return antecipado: a ordem muda entre renders e o estado troca de dono. Critical.
- Dependência faltando em `useEffect`/`useMemo`/`useCallback`: usa valor velho (stale closure), ex.: busca com o filtro anterior. Obrigatório. Todo `eslint-disable` de `exhaustive-deps` sem justificativa: obrigatório.
- Objeto/função recriado a cada render nas deps de `useEffect`: o efeito roda em loop (fetch infinito). Obrigatório.
- Efeito sem cleanup (listener, interval, subscription, fetch sem `AbortController`): vaza e, com resposta fora de ordem, a busca antiga sobrescreve a nova. Obrigatório.
- `useEffect` que só calcula estado derivado de props (`setX(f(props.y))`): render duplo e estado inconsistente por um frame. Calcule no render. Consider.
- Mutar estado direto (`state.push(x); setState(state)`): mesma referência, não re-renderiza. Obrigatório.
- `useState(props.valor)` esperando atualizar quando a prop muda: não atualiza. Use `key` no pai ou derive. Obrigatório.

## Renderização
- `key={index}` em lista que reordena, insere ou remove: estado e input ficam na linha errada. Obrigatório. Lista estática: não aponte.
- Mesmo dado em dois estados (ou estado + cópia calculada): dessincroniza. Consider.

## Desempenho
- `useMemo`/`useCallback`/`React.memo` sem ganho (valor barato, filho não memoizado, deps mudam todo render): só adiciona custo e risco de deps erradas. Consider; não exija memo sem medição.
- Prop objeto/função inline para filho `React.memo`: anula o memo. Consider, só se o memo existia por motivo medido.
- Context com valor que muda a toda hora (posição do mouse, input): re-renderiza todos os consumidores. Consider.
- `<img>` grande sem `next/image` ou sem dimensões: layout shift. Consider.

## Acessibilidade (WCAG 2.2 AA, essencial)
- `<div onClick>`/`<span onClick>` como botão: não recebe foco nem Enter/Espaço. Use `<button>`. Obrigatório.
- Input sem rótulo (`<label htmlFor>`, `aria-label` ou `aria-labelledby`); placeholder não conta. Obrigatório.
- Botão só com ícone sem nome acessível: leitor de tela anuncia "botão". Obrigatório.
- `<img>` sem `alt` (decorativa usa `alt=""`). Obrigatório.
- Modal/drawer sem mover foco ao abrir, sem prender o foco dentro, sem fechar com Esc ou sem devolver o foco ao fechar: usuário de teclado se perde ou fica preso. Obrigatório.
- `outline: none` sem estilo de foco visível substituto. Obrigatório.
- Contraste abaixo de 4.5:1 em texto (3:1 em texto grande e em borda/ícone de controle). Obrigatório quando a cor vem do diff.
- Erro ou status indicado só por cor. Obrigatório.
- Mensagem dinâmica (erro de form, toast, resultado de busca) sem `aria-live`/`role="alert"`: leitor de tela não anuncia. Consider.
- Área clicável menor que 24x24 px sem espaçamento equivalente. Consider.
- ARIA errado: `role` sobrescrevendo semântica nativa, disclosure sem `aria-expanded`. Consider.
- Componente da lib própria alterado: a falha se multiplica em todos os fronts. Suba um nível a severidade de itens de a11y no componente base.

## Testes
- Mudança de comportamento em componente da lib ou em action sem teste do caso novo (incluindo negação de acesso). Obrigatório.

## Falsos positivos comuns
- Falta de `useMemo`/`useCallback`/`React.memo` sem evidência de render caro.
- `key={index}` em lista estática que nunca muda.
- `new Date()` ou `Math.random()` dentro de `useEffect`, handler ou Server Component que não hidrata.
- `NEXT_PUBLIC_` com valor público por natureza (URL de API pública, id de analytics).
- Server Action que delega a checagem de auth a um helper chamado no início dela: confira o helper antes de apontar.
- Prop drilling, componente longo, componente de classe legado: estilo.
