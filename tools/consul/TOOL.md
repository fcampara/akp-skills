# Consul KV

Configuração das aplicações por ambiente (chave/valor). No fluxo AKP: conferir que a config que o card precisa existe no ambiente antes do teste, diagnosticar app que cai por chave faltando e gravar chaves novas.

## Quem usa

| Papel | Para quê |
|---|---|
| devops | dono: planejar, gravar e verificar chaves; conduzir o job de escrita quando o ambiente exige |
| release | conferir que a config do card está aplicada antes de acionar o QA (só leitura) |
| bug-hunter, qa | ler chave e valor na investigação de falha (só leitura) |

## Acesso

- HTTP direto na API do Consul, por ambiente (`hosts`):
  - ler valor: `GET <host>/v1/kv/<caminho>?raw=1` (404 = não existe)
  - listar: `GET <host>/v1/kv/<prefixo>?keys`
  - escrever (só onde permitido): `PUT <host>/v1/kv/<caminho>?dc=<datacenter>` com o valor no corpo; resposta `true`.
- ACL comum: leitura anônima; escrita só com token. Quando o token mora no CI, a escrita passa por um job (`write_via`, em geral Jenkins; ver o pacote `jenkins`).

## Operações comuns

1. **Plano**: para cada app, valor atual × desejado → `create`, `update` ou `skip`. Mostrar o plano antes de gravar (com autorização permanente em `policies.autonomous`, o plano vai no aviso a quem pediu, sem esperar ok).
2. **Gravar**:
   - ambiente em `direct_write_envs`: PUT direto, com o ok exigido em `policies`;
   - demais: pelo `write_via` (um build por app, em sequência); apps em `skip` não vão ao job.
3. **Verificar** no KV depois de gravar; divergência = falha mesmo com o job em SUCCESS.
4. **Recarregar**: conforme `reload` (apps com `watch` leem em minutos; os outros só no boot e pedem restart).
5. **Diagnóstico**: app caindo no boot por chave ausente → listar as chaves que o código lê e comparar com o KV do ambiente.

Caminho da chave = `key_layout` do contexto. Confirme no plano antes de gravar; apps diferentes podem ter prefixos diferentes.

## Travas

- Nunca contornar a ACL (sem token emprestado, sem outro caminho de escrita).
- Escrita em qualquer ambiente só com ok humano, salvo autorização permanente escrita em `policies` (com app e ambiente).
- Produção: só com aprovação humana explícita, chave por chave.
- Nunca exibir valor de segredo em chat, log, tabela ou relatório; mostrar só "bate / não bate" ou o tamanho.
- Restart para recarregar segue as mesmas travas de ambiente.
- Verificação divergente: mostrar o esperado e o lido (mascarados se segredo) e perguntar; não repetir sozinho.
- Sub-agente não escreve no Consul.

## Campos do contexto (`tools_config.consul`)

| Campo | O que é |
|---|---|
| `hosts` | mapa ambiente → host/URL do Consul |
| `datacenter` | dc da escrita, se o local usa |
| `direct_write_envs` | ambientes com escrita direta permitida (pode ser vazio) |
| `write_via` | ferramenta e job usados para gravar nos demais |
| `key_layout` | padrão de caminho por tipo de app |
| `reload` | como cada tipo de app relê a config (watch / restart) |

## Teste de acesso

`check` do `tool.yml`, um por ambiente de `hosts` (`<env>` substituído): só leitura, responde o líder do cluster. Falha de rede = VPN ou host errado.
