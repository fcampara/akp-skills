#!/usr/bin/env python3
"""atualizar_painel — atualiza as tabelas akp_prs e akp_watch do banco compartilhado do OpenBot.

Sem LLM. SÓ LEITURA no GitHub. Token só por variável de ambiente GH_TOKEN (nunca impresso).
NUNCA escreve em akp_cards. Nunca move/apaga o arquivo do banco.

  atualizar_painel.py --db <agent-data.db> [--repos org/a,org/b] [--dry-run]   # busca no GitHub e grava

Colunas de máquina (sobrescritas): titulo, base, head, estado, ci, veredito_shift, mergeable,
atualizado_em, atualizado_por='painel'. Colunas de pessoa/agente (preservadas): card, aguardando.
akp_watch: só linhas com id 'pipe-*' (checks pendentes/falhando); 'vigia-*' e outras não são tocadas.
"""
from __future__ import annotations

import argparse
import importlib.util
import os
import re
import sqlite3
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("github_ci", HERE.parent.parent / "github" / "scripts" / "github_ci.py")
gci = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gci)

TZ = timezone(timedelta(hours=-3))
SHIFT = "shift-cerc[bot]"
VERDICTS = ["APPROVED WITH SUGGESTIONS", "WAITING FOR AUTHOR", "CHANGES REQUESTED", "APPROVED", "REJECTED"]
DEFAULT_REPOS = "cerccom/direct,cerccom/direct-iac"
CARD_RE = re.compile(r"\b([A-Z]{2,6}-\d+)\b")


def now() -> str:
    return datetime.now(TZ).strftime("%Y-%m-%dT%H:%M-03:00")


def connect(path: str, ro: bool = False) -> sqlite3.Connection:
    uri = Path(path).resolve().as_uri() + ("?mode=ro" if ro else "")
    c = sqlite3.connect(uri, uri=True, timeout=10, isolation_level=None)
    c.execute("PRAGMA busy_timeout=10000")
    return c


def shift_verdict(reviews: list[dict], sha: str) -> str:
    mine = [r for r in reviews if ((r.get("user") or {}).get("login") or "").lower() == SHIFT]
    if not mine:
        return "sem revisão do SHIFT"
    last = mine[-1]
    body = " ".join((last.get("body") or "").upper().split())
    v = next((x for x in VERDICTS if x in body), last.get("state") or "?")
    return v + ("" if not last.get("commit_id") or last["commit_id"] == sha else " (commit antigo)")


def ci_text(snap: dict) -> str:
    cnt: dict[str, int] = {}
    for c in snap["checks"]:
        k = {"success": "ok"}.get(c["state"], c["state"])
        cnt[k] = cnt.get(k, 0) + 1
    order = ["ok", "skipped", "neutral"]
    parts = [f"{cnt.pop(k)} {k}" for k in order if k in cnt] + [f"{v} {k}" for k, v in sorted(cnt.items())]
    return " / ".join(parts) or "sem checks"


def collect(gh, repos: list[str], known: dict[str, str]) -> tuple[list[dict], list[dict], list[str]]:
    """Devolve (prs, watches, avisos). Erros de API por PR viram aviso, não derrubam a rodada."""
    prs, watches, warns = [], [], []
    todo: dict[str, tuple[str, int]] = {}
    for repo in repos:
        try:
            for p in gh.paged(f"/repos/{repo}/pulls", {"state": "open"}):
                todo[p["html_url"]] = (repo, p["number"])
        except SystemExit as e:
            warns.append(f"{repo}: {e}")
    for url in known:  # PR já no painel que saiu da lista de abertos: pegar estado final
        m = re.match(r"https://github\.com/([^/]+/[^/]+)/pull/(\d+)$", url)
        if m and url not in todo:
            todo[url] = (m.group(1), int(m.group(2)))
    for url, (repo, n) in todo.items():
        try:
            pr = gh.get(f"/repos/{repo}/pulls/{n}")
            sha = pr["head"]["sha"]
            snap = gci.snapshot(gh, repo, sha)
            reviews = gh.paged(f"/repos/{repo}/pulls/{n}/reviews")
        except SystemExit as e:
            warns.append(f"{repo}#{n}: {e}")
            continue
        estado = "merged" if pr.get("merged") else ("aberto" if pr["state"] == "open" else "fechado")
        if estado == "aberto" and pr.get("draft"):
            estado = "aberto (draft)"
        m = CARD_RE.search(f"{pr['title']} {pr['head']['ref']}")
        prs.append({"url": url, "repo": repo, "numero": n, "card": m.group(1) if m else None,
                    "titulo": pr["title"], "base": pr["base"]["ref"], "head": sha[:9], "estado": estado,
                    "ci": ci_text(snap) + (f"; {snap['overall']}" if snap["overall"] != "success" else ""),
                    "veredito_shift": shift_verdict(reviews, sha),
                    "mergeable": pr.get("mergeable_state") or "?"})
        if estado.startswith("aberto"):
            for c in snap["failed"] + snap["pending"]:
                watches.append({"id": f"pipe-{repo.split('/')[-1]}-{n}-{c['name']}"[:120], "tipo": "check",
                                "alvo": f"{repo}#{n}: {c['name']}", "card": m.group(1) if m else None,
                                "estado": "falhando" if c in snap["failed"] else "em andamento",
                                "detalhe": (c.get("summary") or c["state"])[:200], "link": c.get("url") or url})
    return prs, watches, warns


def write(db: str, prs: list[dict], watches: list[dict]) -> tuple[int, int, int]:
    ts = now()
    c = connect(db)
    try:
        c.execute("BEGIN IMMEDIATE")  # transação curta: só depois de todas as chamadas de API
        for p in prs:
            old = c.execute("SELECT card FROM akp_prs WHERE url=?", (p["url"],)).fetchone()
            card = (old[0] if old and old[0] else None) or p["card"]
            c.execute(
                """INSERT INTO akp_prs(url,repo,numero,card,titulo,base,head,estado,ci,veredito_shift,mergeable,atualizado_em,atualizado_por)
                   VALUES(?,?,?,?,?,?,?,?,?,?,?,?, 'painel')
                   ON CONFLICT(url) DO UPDATE SET titulo=excluded.titulo, base=excluded.base, head=excluded.head,
                     estado=excluded.estado, ci=excluded.ci, veredito_shift=excluded.veredito_shift,
                     mergeable=excluded.mergeable, atualizado_em=excluded.atualizado_em, atualizado_por='painel',
                     card=COALESCE(akp_prs.card, excluded.card)""",
                (p["url"], p["repo"], p["numero"], card, p["titulo"], p["base"], p["head"], p["estado"], p["ci"],
                 p["veredito_shift"], p["mergeable"], ts))
        ids = [w["id"] for w in watches]
        for w in watches:
            c.execute(
                """INSERT INTO akp_watch(id,tipo,alvo,card,dono,estado,detalhe,link,atualizado_em,atualizado_por)
                   VALUES(?,?,?,?,NULL,?,?,?,?, 'painel')
                   ON CONFLICT(id) DO UPDATE SET estado=excluded.estado, detalhe=excluded.detalhe, link=excluded.link,
                     atualizado_em=excluded.atualizado_em, atualizado_por='painel'""",
                (w["id"], w["tipo"], w["alvo"], w["card"], w["estado"], w["detalhe"], w["link"], ts))
        q = "DELETE FROM akp_watch WHERE id LIKE 'pipe-%' AND atualizado_por='painel'"
        if ids:
            q += f" AND id NOT IN ({','.join('?' * len(ids))})"
        gone = c.execute(q, ids).rowcount
        c.execute("COMMIT")
        return len(prs), len(watches), gone
    except Exception:
        try:
            c.execute("ROLLBACK")
        except sqlite3.Error:
            pass
        raise
    finally:
        c.close()


def texto(db: str) -> str:
    c = connect(db, ro=True)
    out = [f"PAINEL CERC · {now()}", ""]
    cards = c.execute("SELECT card,titulo,card_pai,etapa,dono,proximo_passo,bloqueio,pergunta_usuario FROM akp_cards ORDER BY card").fetchall()
    out.append("ETAPAS")
    for card, titulo, pai, etapa, dono, prox, bloq, perg in cards:
        ind = "  " if pai else ""
        s = f"{ind}- {card}: {etapa or '?'} [{dono or '-'}]"
        if bloq:
            s += f" | bloqueio: {bloq}"
        if perg:
            s += f" | pergunta: {perg}"
        out.append(s)
    out += ["", "PRS ABERTOS"]
    prs = c.execute("SELECT repo,numero,card,titulo,head,estado,ci,veredito_shift,mergeable,aguardando FROM akp_prs WHERE estado LIKE 'aberto%' ORDER BY repo,numero").fetchall()
    for repo, n, card, t, head, est, ci, ver, mg, ag in prs or []:
        out.append(f"- {repo}#{n} [{card or '-'}] {t} | {est} @{head} | CI {ci} | SHIFT {ver} | {mg}" + (f" | aguardando: {ag}" if ag else ""))
    if not prs:
        out.append("- nenhum")
    out += ["", "EM WATCH"]
    ws = c.execute("SELECT tipo,alvo,card,dono,estado,detalhe FROM akp_watch ORDER BY id").fetchall()
    for tipo, alvo, card, dono, est, det in ws:
        out.append(f"- {tipo}: {alvo} [{card or '-'}] {est}" + (f" ({dono})" if dono else "") + (f" | {det}" if det else ""))
    if not ws:
        out.append("- nenhum")
    c.close()
    return "\n".join(out)


# ---- saídas ricas: --markdown e --html (só leem o banco; todo texto do banco é dado não confiável) ----
import html as _h


def safe_link(u: str | None) -> str | None:
    u = (u or "").strip()
    return u if u.lower().startswith("https://") and " " not in u and len(u) < 500 else None


def selo(etapa: str | None) -> str:
    e = (etapa or "").lower()
    if re.search(r"n[aã]o iniciad|a iniciar|backlog", e):
        return "⚪"
    if re.search(r"fail|reprov|bloquead|impedid", e):
        return "🔴"
    if re.search(r"aguard|andamento|escrita|roteiro|parcial|teste em|revis", e):
        return "🟡"
    if re.search(r"pront|pass\b|entreg|aprovad|conclu|merged|feito", e):
        return "🟢"
    return "🟡"


def ci_selo(ci: str | None) -> str:
    c = (ci or "").lower()
    if "fail" in c or "failure" in c:
        return "🔴"
    if "pending" in c or "sem checks" in c or not c:
        return "🟡"
    return "🟢"


def carregar(db: str) -> dict:
    c = connect(db, ro=True)
    try:
        cards = [dict(zip(("card", "titulo", "pai", "etapa", "dono", "prox", "bloq", "perg", "link", "em"), r)) for r in c.execute(
            "SELECT card,titulo,card_pai,etapa,dono,proximo_passo,bloqueio,pergunta_usuario,link,atualizado_em FROM akp_cards ORDER BY card")]
        prs = [dict(zip(("repo", "n", "card", "titulo", "head", "estado", "ci", "ver", "mg", "ag", "url", "em"), r)) for r in c.execute(
            "SELECT repo,numero,card,titulo,head,estado,ci,veredito_shift,mergeable,aguardando,url,atualizado_em FROM akp_prs WHERE estado LIKE 'aberto%' ORDER BY repo,numero")]
        ws = [dict(zip(("tipo", "alvo", "card", "dono", "estado", "det", "link", "em"), r)) for r in c.execute(
            "SELECT tipo,alvo,card,dono,estado,detalhe,link,atualizado_em FROM akp_watch ORDER BY id")]
    finally:
        c.close()
    ids = {x["card"] for x in cards}
    pais = [x for x in cards if not x["pai"] or x["pai"] not in ids]
    filhos = {p["card"]: [x for x in cards if x["pai"] == p["card"]] for p in pais}
    esperando = [(x["card"], x["perg"], safe_link(x["link"])) for x in cards if (x["perg"] or "").strip()]
    esperando += [(f"{p['repo'].split('/')[-1]}#{p['n']}", p["ag"], p["url"]) for p in prs if (p["ag"] or "").strip()]
    return {"pais": pais, "filhos": filhos, "prs": prs, "ws": ws, "esperando": esperando}


def _md(s) -> str:
    return " ".join(str(s or "").replace("|", "\\|").split())


def _mdlink(label: str, url: str | None) -> str:
    return f"[{_md(label)}]({url.replace(')', '%29').replace(' ', '%20')})" if url else _md(label)


def markdown(db: str) -> str:
    d = carregar(db)
    o = [f"# Painel CERC", f"_Atualizado em {now()}_", ""]
    o.append("## ⏳ Aguardando o Felipe")
    o += [f"- {_mdlink(k, l)}: {_md(t)}" for k, t, l in d["esperando"]] or ["- nada pendente"]
    for p in d["pais"]:
        subs = d["filhos"][p["card"]]
        prontas = sum(1 for s in subs if selo(s["etapa"]) == "🟢")
        o += ["", f"## {selo(p['etapa'])} {_mdlink(p['card'], safe_link(p['link']))} · {_md(p['titulo'])}",
              f"Etapa: {_md(p['etapa'])} · dono: {_md(p['dono'])}" + (f" · subtarefas prontas: {prontas}/{len(subs)}" if subs else "")]
        if p["bloq"]:
            o.append(f"Bloqueio: {_md(p['bloq'])}")
        if subs:
            o += ["", "| Tarefa | Etapa | Dono | Bloqueio |", "|---|---|---|---|"]
            o += [f"| {_mdlink(s['card'], safe_link(s['link']))} | {selo(s['etapa'])} {_md(s['etapa'])} | {_md(s['dono'])} | {_md(s['bloq']) or '—'} |" for s in subs]
    o += ["", "## PRs abertos"]
    if d["prs"]:
        o += ["| PR | Título | Card | CI | SHIFT | Merge | Aguardando |", "|---|---|---|---|---|---|---|"]
        for p in d["prs"]:
            t = _md(p["titulo"])
            t = t if len(t) <= 60 else t[:57] + "..."
            o.append(f"| {_mdlink('#' + str(p['n']), p['url'])} `{_md(p['repo'].split('/')[-1])}` | {t} | {_md(p['card']) or '—'} | {ci_selo(p['ci'])} {_md(p['ci'])} | {_md(p['ver'])} | {_md(p['mg'])} | {_md(p['ag']) or '—'} |")
    else:
        o.append("- nenhum")
    o += ["", "## Em watch"]
    o += [f"- {_mdlink(w['alvo'], safe_link(w['link']))} · {_md(w['tipo'])} · **{_md(w['estado'])}**" + (f" · {_md(w['det'])}" if w["det"] else "") + (f" · {_md(w['dono'])}" if w["dono"] else "")
          for w in d["ws"]] or ["- nenhum"]
    return "\n".join(o)


CSS = """
.p{font-family:var(--font-sans,system-ui,sans-serif);color:var(--foreground,#1a1a1a);font-size:14px;line-height:1.45}
.p *{box-sizing:border-box}.p a{color:var(--accent,#2563eb)}.p .muted{color:var(--muted,#6b7280)}
.p .bar{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin:8px 0}
.p input[type=search]{flex:1;min-width:160px;padding:6px 10px;border:1px solid var(--border,#e5e7eb);border-radius:var(--radius,8px);background:var(--card,#fff);color:inherit}
.p .chip{padding:3px 10px;border:1px solid var(--border,#e5e7eb);border-radius:999px;background:var(--card,#fff);color:inherit;cursor:pointer;font:inherit}
.p .chip.on{background:var(--accent,#2563eb);color:#fff;border-color:var(--accent,#2563eb)}
.p .box{border:1px solid var(--border,#e5e7eb);border-radius:var(--radius,8px);background:var(--card,#fff);padding:12px;margin:10px 0}
.p .wait{border-color:var(--destructive,#dc2626)}
.p h2{font-size:15px;margin:0 0 6px}.p h3{font-size:14px;margin:0}
.p .prog{height:6px;background:var(--border,#e5e7eb);border-radius:999px;overflow:hidden;margin:6px 0}
.p .prog>i{display:block;height:100%;background:var(--success,#16a34a)}
.p details{border-top:1px solid var(--border,#e5e7eb);padding:6px 0}.p summary{cursor:pointer;display:flex;gap:8px;align-items:center;flex-wrap:wrap}
.p .tag{font-size:12px;padding:1px 8px;border-radius:999px;border:1px solid var(--border,#e5e7eb)}
.p .bad{color:var(--destructive,#dc2626)}.p .ok{color:var(--success,#16a34a)}
.p table{border-collapse:collapse;width:100%}.p th,.p td{text-align:left;padding:4px 8px;border-top:1px solid var(--border,#e5e7eb);vertical-align:top}
.p button.ask{margin-left:auto;padding:2px 10px;border:1px solid var(--border,#e5e7eb);border-radius:var(--radius,8px);background:transparent;color:inherit;cursor:pointer;font:inherit}
.p .hide{display:none!important}
"""
JS = """
(function(){var root=document.querySelector('.p'),on='',q='';
function ap(){root.querySelectorAll('.cardbox').forEach(function(c){var any=false;
c.querySelectorAll('.row').forEach(function(r){var ok=(!on||r.dataset.dono===on)&&(!q||r.dataset.t.indexOf(q)>-1);r.classList.toggle('hide',!ok);if(ok)any=true;});
var head=(!on||c.dataset.dono===on)&&(!q||c.dataset.t.indexOf(q)>-1);c.classList.toggle('hide',!(any||head));});}
root.querySelectorAll('.chip').forEach(function(b){b.addEventListener('click',function(){on=b.dataset.dono||'';root.querySelectorAll('.chip').forEach(function(x){x.classList.toggle('on',x===b);});ap();});});
root.querySelector('input[type=search]').addEventListener('input',function(e){q=e.target.value.toLowerCase();ap();});
root.querySelectorAll('button.ask').forEach(function(b){b.addEventListener('click',function(e){e.preventDefault();e.stopPropagation();if(window.openbotPage&&window.openbotPage.sendMessage){window.openbotPage.sendMessage('Status de '+b.dataset.card+'?');}});});
})();
"""


def html_doc(db: str) -> str:
    d = carregar(db)
    e = lambda s: _h.escape(str(s if s is not None else ""), quote=True)

    def a(label, url):
        u = safe_link(url)
        return f'<a href="{e(u)}" target="_blank" rel="noopener noreferrer">{e(label)}</a>' if u else e(label)

    donos = sorted({x["dono"] for subs in d["filhos"].values() for x in subs if x["dono"]} | {p["dono"] for p in d["pais"] if p["dono"]})
    o = ['<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">',
         f"<title>Painel CERC</title><style>{CSS}</style></head><body><div class=\"p\">",
         f'<h2>Painel CERC <span class="muted" style="font-weight:400">· atualizado em {e(now())}</span></h2>',
         '<div class="bar"><input type="search" placeholder="Buscar card, dono, etapa..." aria-label="Buscar">'
         '<button class="chip on" data-dono="">todos</button>' + "".join(f'<button class="chip" data-dono="{e(x)}">{e(x)}</button>' for x in donos) + "</div>"]
    o.append('<div class="box wait"><h3>⏳ Aguardando o Felipe</h3>')
    o.append("<ul>" + "".join(f"<li>{a(k, l)}: {e(t)}</li>" for k, t, l in d["esperando"]) + "</ul></div>" if d["esperando"]
             else '<p class="muted">Nada pendente.</p></div>')
    for p in d["pais"]:
        subs = d["filhos"][p["card"]]
        prontas = sum(1 for s in subs if selo(s["etapa"]) == "🟢")
        pct = int(100 * prontas / len(subs)) if subs else (100 if selo(p["etapa"]) == "🟢" else 0)
        txt = " ".join(str(v or "") for v in (p["card"], p["titulo"], p["etapa"], p["dono"])).lower()
        o.append(f'<section class="box cardbox" data-dono="{e(p["dono"])}" data-t="{e(txt)}">')
        o.append(f'<div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap"><h3>{selo(p["etapa"])} {a(p["card"], p["link"])} · {e(p["titulo"])}</h3>'
                 f'<span class="tag">{e(p["dono"])}</span><button class="ask" data-card="{e(p["card"])}">Perguntar</button></div>')
        o.append(f'<div class="muted">{e(p["etapa"])}' + (f' · <span class="bad">bloqueio: {e(p["bloq"])}</span>' if p["bloq"] else "") + "</div>")
        o.append(f'<div class="prog" title="{prontas}/{len(subs)} subtarefas prontas"><i style="width:{pct}%"></i></div><div class="muted">{prontas}/{len(subs)} subtarefas prontas</div>')
        for s in subs:
            t = " ".join(str(v or "") for v in (s["card"], s["titulo"], s["etapa"], s["dono"], s["prox"], s["bloq"])).lower()
            o.append(f'<details class="row" data-dono="{e(s["dono"])}" data-t="{e(t)}"><summary>{selo(s["etapa"])} <b>{a(s["card"], s["link"])}</b>'
                     f'<span>{e(s["etapa"])}</span><span class="tag">{e(s["dono"])}</span>'
                     f'<button class="ask" data-card="{e(s["card"])}">Perguntar</button></summary>'
                     f'<div class="muted">Próximo passo: {e(s["prox"]) or "—"}</div>'
                     + (f'<div class="bad">Bloqueio: {e(s["bloq"])}</div>' if s["bloq"] else "") + "</details>")
        o.append("</section>")
    o.append('<div class="box"><h3>PRs abertos</h3>')
    if d["prs"]:
        o.append("<table><tr><th>PR</th><th>Título</th><th>Card</th><th>CI</th><th>SHIFT</th><th>Merge</th><th>Aguardando</th></tr>")
        for p in d["prs"]:
            t = str(p["titulo"] or "")
            t = t if len(t) <= 60 else t[:57] + "..."
            o.append(f'<tr><td>{a("#" + str(p["n"]), p["url"])} <span class="muted">{e(p["repo"].split("/")[-1])}</span></td><td>{e(t)}</td><td>{e(p["card"]) or "—"}</td>'
                     f'<td>{ci_selo(p["ci"])} {e(p["ci"])}</td><td>{e(p["ver"])}</td><td>{e(p["mg"])}</td><td>{e(p["ag"]) or "—"}</td></tr>')
        o.append("</table>")
    else:
        o.append('<p class="muted">Nenhum.</p>')
    o.append('</div><div class="box"><h3>Em watch</h3>')
    o.append("<ul>" + "".join(f'<li>{a(w["alvo"], w["link"])} · {e(w["tipo"])} · <b class="{"bad" if "falh" in str(w["estado"]) else ""}">{e(w["estado"])}</b>'
                              + (f' · <span class="muted">{e(w["det"])}</span>' if w["det"] else "") + "</li>" for w in d["ws"]) + "</ul>" if d["ws"]
             else '<p class="muted">Nenhum.</p>')
    o.append(f"</div></div><script>{JS}</script></body></html>")
    return "".join(o)


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--db", default=os.environ.get("PAINEL_DB"))
    ap.add_argument("--repos", default=DEFAULT_REPOS)
    ap.add_argument("--texto", action="store_true")
    ap.add_argument("--markdown", action="store_true")
    ap.add_argument("--html", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--api", default=os.environ.get("GITHUB_API", gci.API))
    a = ap.parse_args()
    if not a.db or not os.path.exists(a.db):
        sys.exit("Banco não encontrado: passe --db ou defina PAINEL_DB.")
    try:
        if a.texto:
            print(texto(a.db))
            return 0
        if a.markdown:
            print(markdown(a.db))
            return 0
        if a.html:
            print(html_doc(a.db))
            return 0
        tok = os.environ.get("GH_TOKEN", "").strip()
        if not tok:
            sys.exit("Sem token: defina GH_TOKEN no ambiente.")
        c = connect(a.db, ro=True)
        known = {r[0]: r[1] for r in c.execute("SELECT url, card FROM akp_prs")}
        c.close()
        prs, watches, warns = collect(gci.GH(tok, a.api, 30), [r.strip() for r in a.repos.split(",") if r.strip()], known)
        for w in warns:
            print("AVISO", w, file=sys.stderr)
        if a.dry_run:
            print(f"dry-run: {len(prs)} PRs, {len(watches)} watches")
            return 0
        n, w, gone = write(a.db, prs, watches)
        print(f"ok: {n} PRs gravados, {w} watches gravados, {gone} watches removidos" + (f", {len(warns)} avisos" if warns else ""))
        return 2 if warns else 0
    except sqlite3.OperationalError as e:
        print(f"Erro de banco (travado ou tabela ausente): {e}", file=sys.stderr)
        return 3


if __name__ == "__main__":
    sys.exit(main())
