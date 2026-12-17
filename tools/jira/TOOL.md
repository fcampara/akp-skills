# Jira

Tracker dos cards. No fluxo AKP o status do card é o que o time humano lê; cada papel move o status na hora da sua ação. Comentários são raros e regulados pelo contexto.

## Quem usa

Todos os papéis que executam uma etapa do card movem o status dela. Quem comenta, cria e anexa é definido em `policies` e o fluxo do tracker (`.akp/tools/<tracker>/workflow.yml`). Padrão comum: QA anexa evidências; Release faz o comentário final único no card pai; orquestrador cuida do status do card pai.

## Acesso

- MCP do Atlassian (`atlassian`). Carregar as ferramentas antes (ex.: `ToolSearch select:getJiraIssue,transitionJiraIssue,searchJiraIssuesUsingJql,createJiraIssue,addOrEditJiraIssueComment`).
- `cloudId` do contexto (`cloud_id`) como argumento de primeiro nível; se faltar, `getAccessibleAtlassianResources` uma vez.
- Operação sem ferramenta primária: `discover` e depois `executeRead` / `executeWrite` / `executeDestructive` conforme o risco. Nunca inventar nome de operação.
- Respostas grandes: `responseFields` ou `view: compact`.

## Operações comuns

1. **Transicionar**: quem faz a ação move na hora, no mesmo turno: `transitionJiraIssue` (`cloudId` do contexto) com `targetStatus` igual ao nome exato do fluxo do tracker (`.akp/tools/<tracker>/workflow.yml`); depois `getJiraIssue` para confirmar (a ferramenta pode responder sucesso sem aplicar). Atualizar também a linha do card no quadro de cards (`team.board_table`).
2. **Bloquear**: mover para o status de impedimento e, na hora, comentar no card o que impede, desde quando e o que destrava (se `policies` permitir esse comentário). Revalidar a causa periodicamente; comentar só quando ela mudar ou acabar.
3. **Bug achado durante um card**: Sub-task do card pai (mesmo projeto; se o pai for Sub-task, subir ao nível de cima). Antes, buscar duplicata: `parent = <PAI> AND issuetype = Bug AND text ~ "termo"`. Depois de criar, confirmar `parent` e tipo com `getJiraIssue`.
4. **Evidências**: anexar só o que o contexto define (ex.: vídeo por critério, relatório); conferir a lista de anexos antes de enviar.
   - Vídeo: sempre `.mp4` H.264 (`yuv420p`, sem áudio, `+faststart`), nunca `.webm` (a prévia do `.webm` no Jira não é garantida; o `.mp4` H.264 toca em qualquer navegador). Converter ANTES do primeiro upload, porque o MCP não apaga anexo: `ffmpeg -i in.webm -c:v libx264 -preset medium -crf 26 -pix_fmt yuv420p -vf "scale=trunc(iw/2)*2:trunc(ih/2)*2" -movflags +faststart -an out.mp4` (fica ~6x menor).
   - O ffmpeg do Playwright não tem libx264: usar o do pacote `imageio-ffmpeg` (`python -c "import imageio_ffmpeg;print(imageio_ffmpeg.get_ffmpeg_exe())"`).
5. **Comentário final**: único, no card pai, pelo papel que o contexto define, citando anexos pelo nome (nunca caminho local).
6. **Sprint**: quadro com sprint só mostra o que está na sprint ativa. Achar o id: JQL `project = <P> AND cf[<campo sprint>] in openSprints()` e ler o sprint com `state: active`; colocar com `transitionJiraIssue` + `sprint: {id}` (pode ir junto com `targetStatus`). Subtarefa herda a sprint do pai. Conferir com `cf[<campo>] = <id>`. Momento de colocar: `refinement_done` (fim do refinamento).
7. **Varredura**: JQL por projeto e status para achar cards parados ou na coluna errada.

Dicas de JQL: campos de texto usam `~` / `!~` (não `=`); `statusCategory` aceita só To Do, In Progress, Done; coluna de quadro é status, use `status in (...)`.

## Travas

- Comentário: só os casos que `policies` e `comments.allowed_without_approval` do fluxo do tracker liberam; qualquer outro, só com ok humano. Comentário parcial de trabalho vai para o arquivo de resumo do card, não para o tracker.
- "Não escreva no tracker" numa tarefa ou fluxo vale para comentários; mover status pelo fluxo do tracker é permitido (e esperado).
- Status: na hora da ação, pelo agente principal que a executou. Sub-agente nunca transiciona, comenta, cria nem anexa.
- Status inexistente no workflow: não chutar nome; usar o equivalente do fluxo do tracker (`.akp/tools/<tracker>/workflow.yml`) e avisar.
- Criar card só com autorização do escopo; nunca Bug avulso com link no lugar de Sub-task.
- Fechar ou mover card de outra pessoa para fora do fluxo: só com ok humano.
- O MCP não apaga anexo: anexo errado = informar o nome e pedir a remoção ao humano.
- Nada de token, credencial, dado pessoal, dado de cliente ou caminho local em comentário ou anexo.

## Campos do contexto (`tools_config.jira`)

| Campo | O que é |
|---|---|
| `site` | host do site Atlassian |
| `cloud_id` | cloudId do site |
| `projects` | chaves de projeto usadas pelo time |

Status por momento e quem move, colunas do quadro e o papel dono de cada uma, janela da varredura e comentários liberados: o fluxo do tracker (`.akp/tools/<tracker>/workflow.yml`). Quem comenta, cria e anexa: `policies`.

## Teste de acesso

Sem `check` de shell. Pelo MCP: `atlassianUserInfo` (sessão) e `getAccessibleAtlassianResources` (o `cloud_id` do contexto aparece na lista). Falha = pedir sign-in do usuário no MCP.
