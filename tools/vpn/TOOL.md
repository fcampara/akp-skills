# VPN (por adaptador)

VPN necessária para alcançar recursos privados da nuvem. O fluxo pede só "uma VPN"; o programa por baixo (Pritunl, OpenVPN, WireGuard...) é escolhido pelo contexto. Só o papel `owner` conecta; os outros pedem a ele. A ferramenta `gcp` depende dela (`vpn_required`).

## Quem usa

| Papel | Para quê |
|---|---|
| release (o `owner`) | liga antes de trabalhar na nuvem, confere, desliga ao terminar |
| demais | não conectam; pedem ao `owner` |

## Comandos (iguais para todo provedor)

```bash
python -I {engine_root}/tools/vpn/scripts/vpn.py --provider <provedor> --set chave=valor ... up --pin-file <cofre>/<SEGREDO>
python -I ... status     # exit 0 = ativo, 1 = inativo, 3 = erro
python -I ... down       # desliga e confere
```

Exemplo Pritunl: `--provider pritunl --set client=<caminho> --set profile_id=<id> --set address_prefix=10.11.40.`

## Processo

1. `up` antes de qualquer trabalho em rede privada; esperar até ~60 s.
2. Trabalhar (ver `gcp`).
3. `down` ao terminar e conferir inativo.
4. Falha de autenticação: ver os logs do cliente e reportar; nunca tentar outro perfil, conta ou rede.

## Adicionar um provedor novo

1. Criar `scripts/providers/<provedor>.py` com `status(cfg)`, `up(cfg, pin_file, wait)`, `down(cfg)` e `ClientError` (contrato no topo de `providers/pritunl.py`).
2. No contexto, `tools_config.vpn.provider: <provedor>` e um bloco `<provedor>:` com os campos dele.
3. Acrescentar um teste em `tools/tests/test_tool_scripts.py`. Nada mais muda.

## Travas

- Segredo só por arquivo do cofre; nunca no chat, comando impresso ou arquivo de trabalho.
- Só o `owner` conecta. Sem VPN quando exigida, reportar, não contornar.
- Desligar ao terminar.

## Campos do contexto (`tools_config.vpn`)

| Campo | O que é |
|---|---|
| `provider` | adaptador a usar |
| `owner` | papel que conecta |
| `<provedor>` | campos do adaptador (Pritunl: `client`, `profile_id`, `address_prefix`) |
