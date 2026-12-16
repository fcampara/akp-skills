# Atlantis

Terraform dirigido por PR: o plan aparece como comentário do PR e o apply é pedido por comentário. No fluxo AKP o plan é conferido por script e o apply é sempre decisão humana.

## Quem usa

| Papel | Para quê |
|---|---|
| release (ou `plan_owner`) | roda o plan, confere o resultado esperado, leva o resultado ao humano |
| devops | abre o PR de IaC; diagnostica falha de plan |
| reviewer | lê o plan antes da aprovação |

## Processo

1. PR no repo de IaC (`repos`); a branch real pode não ser a default (`branch` no contexto).
2. Plan: comentário `atlantis plan` no PR (ação do `plan_owner`).
3. Ler o comentário do plan: `github_ci.py comments --repo <org/repo> --pr N --grep "Plan:" --user <bot>` e conferir:

```bash
python -I {engine_root}/tools/atlantis/scripts/plan_check.py --file plan.txt \
  --expect "1 to add, 0 to change, 0 to destroy" --forbid-env INT,PRD
```

   Exit 0 = igual ao esperado; 1 = PARAR (destroy, mudança inesperada, `Error:`, ambiente protegido com mudança, resumo ausente).
4. PARAR: não aplicar; levar o plan ao humano `apply_approver` com o motivo.
5. Apply (`atlantis apply`): só com ok explícito do humano, por PR e por ambiente, citando as palavras dele. O humano também pode aplicar sozinho.

## Travas

- Nunca apply sem ok explícito por PR e ambiente; ok de um PR/ambiente não vale para outro.
- Plan com destroy ou mudança inesperada: parar e levar ao humano (ex.: plan que apagaria um segredo).
- Atenção a módulos com política de IAM autoritativa (ver `known_risks`): o plan pode remover permissões existentes.
- IAM na nuvem só via IaC, nunca direto.
- O script só lê texto de plan; não executa plan nem apply.

## Campos do contexto (`tools_config.atlantis`)

| Campo | O que é |
|---|---|
| `repos` | repos de IaC atendidos |
| `branch` | branch real de trabalho, se diferente da default |
| `plan_owner` | quem roda e confere o plan |
| `apply_approver` | humano que autoriza apply |
| `protected_envs` | ambientes sem mudança sem ok explícito |
| `known_risks` | armadilhas do repo |
