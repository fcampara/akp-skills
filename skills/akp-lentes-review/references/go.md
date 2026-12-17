# Lente: Go

Adaptado de affaan-m/ECC@9e53ece (agents/go-reviewer.md), licença MIT.

Quando abrir: o diff toca arquivos .go, go.mod ou go.sum.

## Correção
- Erro descartado com `_` ou não checado (ex.: `rows.Err()`, `tx.Commit()`, `json.Unmarshal`): falha silenciosa, segue com dado zerado. Obrigatório; Critical se for commit/escrita.
- `return err` sem contexto em camada de serviço: o log mostra "EOF" sem dizer onde. Consider.
- `err == ErrX` em erro que pode vir embrulhado: a comparação falha depois de um `%w`. Use `errors.Is/As`. Obrigatório.
- `panic` para erro recuperável em handler ou lib: derruba o processo (ou só a goroutine se houver recover). Obrigatório.
- `defer` dentro de loop (`defer rows.Close()`, `defer f.Close()`): recursos só liberam no fim da função; esgota conexões ou descritores. Obrigatório.
- Falta de `defer resp.Body.Close()` em cliente HTTP: vaza conexão. Obrigatório.
- Variável de loop capturada por goroutine/closure em Go < 1.22 (ver go.mod): todas veem o último valor. Obrigatório.
- Map nil escrito (`var m map[string]T; m[k] = v`): panic. Obrigatório.

## Concorrência
- Estado compartilhado (map, slice, contador, var de pacote) lido e escrito por goroutines sem mutex/atomic: data race, map concorrente dá fatal error. Critical.
- Goroutine sem `context` ou sinal de parada: vaza a cada requisição até estourar memória. Obrigatório.
- Envio em canal sem buffer sem receptor garantido (ex.: receptor retornou cedo por timeout): goroutine bloqueada para sempre. Obrigatório.
- `Lock()` sem `defer Unlock()` com retorno antecipado ou panic no meio: deadlock. Obrigatório.
- Goroutines disparadas sem `WaitGroup`/errgroup: a função retorna antes do trabalho acabar, erros se perdem. Obrigatório.
- `context.Background()` no meio do fluxo de requisição: ignora cancelamento e timeout do chamador. Obrigatório.
- `http.Client` sem `Timeout` ou chamada sem contexto com prazo: uma dependência lenta prende goroutines. Obrigatório.

## Dados
- Query dentro de loop: N+1. Obrigatório em caminho quente; senão Consider.
- `sql.Rows` sem `Close` ou sem checar `rows.Err()` ao final. Obrigatório.

## Segurança
- `fmt.Sprintf`/concatenação montando SQL com entrada externa: SQL injection. Critical.
- Entrada externa em `os/exec` (principalmente via `sh -c`): command injection. Critical.
- Caminho do usuário sem `filepath.Clean` + checagem de prefixo: path traversal. Critical.
- `InsecureSkipVerify: true` fora de teste: MITM. Critical.
- `unsafe` sem justificativa. Obrigatório.
- Segredo no código: Critical. Reporte só arquivo:linha e o tipo, nunca o valor.

## Desempenho
- Concatenação de string em loop grande: use `strings.Builder`. Consider.
- `append` em loop com tamanho conhecido sem `make([]T, 0, n)`. Consider, só em caminho quente.

## Testes
- Código concorrente novo sem teste rodando com `-race`. Consider.
- Lógica nova de erro/borda sem teste do caso de erro. Obrigatório.

## Falsos positivos comuns
- Funções longas, aninhamento, nome de pacote, mensagem de erro com maiúscula, teste não table-driven: estilo.
- `ctx` fora da primeira posição: convenção, não defeito.
- `_` em retorno que não é erro, ou erro de `fmt.Fprintf` em `http.ResponseWriter`.
- Variável de loop capturada em módulo com `go 1.22` ou superior no go.mod.
- Var de pacote só lida após o init (config, regex compilada): não é race.
