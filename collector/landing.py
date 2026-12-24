"""이번 주 한눈에 (사내 링크로 여는 주간 첫 화면).

docs/weekly/index.html      가장 최근 주
docs/weekly/<주차>.html      주차별 (맨 위 주차 선택으로 이동)
docs/weekly/<주차>.json, docs/weekly/latest.json   같은 내용의 데이터 (다른 도구·사내 LLM이 읽기 좋게)

구성
1. 하이라이트 2개 (AI·AX 하나, 반도체 하나): 주간 하이라이트(feature) 대본에서 제목·핵심 숫자·'우리에게' 한 줄.
   누르면 1분짜리 모션 페이지(weekly/feature/<앱>/<주차>.html). 대본이 없으면 카드뉴스 첫 장으로 대신함.
2. 탭별 이번 주 핵심 5개: AI·AX, 반도체(카드뉴스에 뽑힌 순), 계측·검사(계측·검사 픽).
3. 나머지 전체 목록: 접혀 있고, 검색·앱·태그로 거름.

모델을 새로 부르지 않습니다. 카드 편집·하이라이트 대본·계측·검사 볼 포인트는 저장된 결과(edit_cache.json, feature JSON)만 씁니다.
"""
from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

from .render import e, fmt_date, safe_url

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "weekly"
FONT = "https://cdn.jsdelivr.net/npm/pretendard@1.3.9/dist/web/variable/pretendardvariable-dynamic-subset.min.css"
TOP = 5
APP_NAME = {"ai": "AI·AX", "semi": "반도체"}


def _clip(t: str | None, n: int) -> str:
    t = " ".join(str(t or "").split())
    return t if len(t) <= n else t[: n - 1].rstrip() + "…"


def _feature(app_id: str, key: str) -> dict | None:
    p = OUT / "feature" / app_id / f"{key}.json"
    try:
        return json.loads(p.read_text("utf-8")) if p.exists() else None
    except ValueError:
        return None


def highlight(app_id: str, key: str, cards: list[dict]) -> dict | None:
    """하이라이트 카드 한 장: 하이라이트 대본이 있으면 그것, 없으면 카드뉴스 첫 장."""
    f = _feature(app_id, key)
    if f and f.get("scenes"):
        sc = [s for s in f["scenes"] if isinstance(s, dict)]
        hook = next((s for s in sc if s.get("type") == "hook"), {})
        num = next((s for s in sc if s.get("type") == "number" and s.get("value")), None)
        if not num:
            cmp_ = next((s for s in sc if s.get("type") == "compare" and s.get("items")), None)
            if cmp_:
                last = cmp_["items"][-1]
                num = {"value": last.get("value"), "label": f'{last.get("label", "")} · {cmp_.get("caption", "")}'.strip(" ·")}
        ins = next((s for s in sc if s.get("type") == "insight"), {})
        return {"app": app_id, "kicker": f.get("kicker") or "", "title": hook.get("text") or f.get("title"),
                "sub": hook.get("sub") or "", "story": f.get("title"), "num": (num or {}).get("value"),
                "num_label": _clip((num or {}).get("label") or (num or {}).get("caption"), 60),
                "for_us": _clip(ins.get("text"), 120), "for_us_label": ins.get("label") or "우리에게",
                "href": f"feature/{app_id}/{key}.html", "orig": f.get("link"), "sources": f.get("sources") or []}
    if not cards:
        return None
    c = cards[0]
    v = c.get("visual") if isinstance(c.get("visual"), dict) else {}
    return {"app": app_id, "kicker": c["section"]["title"], "title": c.get("headline") or c["item"]["title"],
            "sub": _clip(c.get("ko") or c.get("summary"), 110), "story": c["item"]["title"],
            "num": v.get("value") if v.get("type") == "number" else None, "num_label": _clip(v.get("label"), 60),
            "for_us": _clip(c.get("for_us"), 120), "for_us_label": "우리에게",
            "href": f"{app_id}/cards/{key}.html", "orig": c["item"].get("orig") or c["item"].get("link"), "sources": c.get("sources") or []}


def card_row(c: dict) -> dict:
    it = c["item"]
    return {"id": it["id"], "title": c.get("headline") or it["title"], "orig_title": it["title"],
            "line": _clip(c.get("ko") or c.get("summary") or c.get("why"), 110), "for_us": _clip(c.get("for_us"), 120),
            "source": it.get("source"), "n_sources": len(c.get("sources") or []), "date": (it.get("published") or "")[:10],
            "tags": (c.get("tags") or [])[:3], "link": it.get("orig") or it.get("link"), "kind": it.get("kind")}


def _lead(t: str) -> str:
    """제목 첫 낱말 (회사·기관 이름인 경우가 많음): 같은 소식을 여러 매체가 쓴 것을 한 번만 보이게."""
    w = (t or "").replace("…", " ").replace(",", " ").split()
    return w[0].strip("'\"‘’“”[]()").lower() if w else ""


def mi_rows(news: list[dict], papers: list[dict], angles: dict, skip_titles: list[str] = ()) -> list[dict]:
    from .cards import _related
    nw: list[dict] = []
    for it in news:
        if any(_related(it["title"], o["title"]) or _lead(it["title"]) == _lead(o["title"]) for o in nw):
            continue
        if any(_related(it["title"], t) or _lead(it["title"]) == _lead(t) for t in skip_titles):
            continue
        nw.append(it)
    pool = nw[:3] + papers[:2]
    pool += [i for i in nw[3:] + papers[2:] if i not in pool]
    rows = []
    for it in pool[:TOP]:
        rows.append({"id": it["id"], "title": it["title"], "orig_title": it["title"],
                     "line": _clip(it.get("ko_summary") or it.get("summary"), 110), "for_us": _clip(angles.get(it["id"]), 120),
                     "source": it.get("source"), "n_sources": 1, "date": (it.get("published") or "")[:10],
                     "tags": (it.get("tags") or [])[:3], "link": it.get("orig") or it.get("link"), "kind": it.get("kind")})
    return rows


def collect(per_app: dict[str, dict], key: str) -> dict:
    """한 주의 화면 데이터."""
    from . import mi, weekly
    from . import cards as cardmod
    d: dict = {"week": key, "highlights": [], "tabs": [], "rest": [], "counts": {}}
    shown: set[str] = set()
    monday = None
    for app_id in ("ai", "semi"):
        if key not in per_app.get(app_id, {}):
            continue
        monday, data = per_app[app_id][key]
        cards = weekly.pick_with_images(data, False)
        cardmod.enhance(cards, data["app"]["title"], weekly.EDIT_CACHE)  # 저장된 편집만 붙음 (모델 없으면)
        h = highlight(app_id, key, cards)
        if h:
            d["highlights"].append(h)
        rows = [card_row(c) for c in cards[:TOP]]
        d["tabs"].append({"id": app_id, "name": APP_NAME[app_id], "rows": rows})
        shown.update(r["id"] for r in rows)
        d["counts"][app_id] = sum(len(s["items"]) for s in data["sections"])
        if app_id == "semi":
            news, papers, angles = weekly.mi_parts(data, False)
            mrows = mi_rows(news, papers, angles, [r["orig_title"] for r in rows])
            d["tabs"].append({"id": "mi", "name": "계측·검사", "rows": mrows})
            shown.update(r["id"] for r in mrows)
        for s in data["sections"]:
            for it in s["items"]:
                d["rest"].append({"id": it["id"], "app": app_id, "section": s["title"], "title": it["title"],
                                  "source": it.get("source"), "date": (it.get("published") or "")[:10],
                                  "tags": it.get("tags") or [], "mi": app_id == "semi" and mi.is_mi(it),
                                  "focus": it.get("focus") or 0, "link": it.get("link")})
    seen: set[str] = set()
    rest = []
    for r in d["rest"]:
        if r["id"] in shown or r["id"] in seen:
            continue
        seen.add(r["id"])
        rest.append(r)
    rest.sort(key=lambda r: r["date"], reverse=True)
    rest.sort(key=lambda r: -r["focus"])
    d["rest"] = rest
    d["counts"]["mi"] = sum(1 for r in rest if r["mi"]) + sum(len(t["rows"]) for t in d["tabs"] if t["id"] == "mi")
    if monday:
        d["monday"] = monday.isoformat()
        d["range"] = f"{monday:%Y.%m.%d} ~ {monday + timedelta(days=6):%m.%d}"
    return d


# ---------------------------------------------------------------- 화면
CSS = r"""
:root{color-scheme:dark;--ink:#f2f6ff;--mute:#9fb0c8;--line:rgba(255,255,255,.12);--card:rgba(255,255,255,.05);
 --ai:#a5b4fc;--semi:#22d3ee;--mi:#5eead4;--warm:#ff7a1a;--bg1:#0b1f4d;--bg2:#03060d}
*{box-sizing:border-box;min-width:0}
html{scroll-padding-top:70px}
body{margin:0;color:var(--ink);background:radial-gradient(120% 70% at 10% 0%,var(--bg1),var(--bg2) 70%) fixed;background-color:var(--bg2);
 font:16px/1.6 "Pretendard Variable",Pretendard,-apple-system,"Apple SD Gothic Neo","Malgun Gothic",sans-serif;-webkit-font-smoothing:antialiased;font-feature-settings:"tnum" 1;overflow-x:clip}
a{color:inherit}
.wrap{max-width:1200px;margin:0 auto;padding:22px 20px 60px}
header{display:flex;flex-wrap:wrap;align-items:flex-end;gap:12px 20px;margin-bottom:22px}
header .t{margin-right:auto}
.kick{font-size:13.5px;font-weight:700;color:var(--semi)}
h1{font-size:clamp(32px,5vw,52px);line-height:1.05;margin:6px 0 6px;font-weight:900;letter-spacing:-.03em}
.meta{color:var(--mute);font-size:14.5px}.meta b{color:var(--ink)}
.ctl{display:flex;flex-wrap:wrap;gap:8px;align-items:center}
select,.btn,input{font:inherit;font-size:14px;color:var(--ink);background:rgba(255,255,255,.06);border:1px solid rgba(255,255,255,.22);border-radius:999px;padding:8px 14px;min-height:40px}
select option{color:#111}
.btn{text-decoration:none;font-weight:600;cursor:pointer;display:inline-flex;align-items:center}
.btn:hover{background:rgba(255,255,255,.12)}
:focus-visible{outline:2px solid var(--semi);outline-offset:2px}
.hls{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,460px),1fr));gap:18px}
.hl{position:relative;display:flex;flex-direction:column;gap:10px;padding:26px 26px 22px;border-radius:22px;text-decoration:none;overflow:hidden;
 background:linear-gradient(160deg,rgba(255,255,255,.09),rgba(255,255,255,.02));border:1px solid var(--line);min-height:330px}
.hl::before{content:"";position:absolute;inset:auto -30% -60% auto;width:70%;height:90%;border-radius:50%;background:var(--acc);opacity:.16;filter:blur(40px)}
.hl.ai{--acc:var(--ai)}.hl.semi{--acc:var(--semi)}
.hl .k{font-size:13.5px;font-weight:800;color:var(--acc)}
.hl h2{font-size:clamp(26px,3.4vw,38px);line-height:1.15;margin:0;font-weight:900;letter-spacing:-.03em;word-break:keep-all}
.hl .sub{color:var(--mute);font-size:15.5px;margin:0}
.hl .num{display:flex;align-items:baseline;gap:12px;flex-wrap:wrap;margin-top:auto}
.hl .num b{font-size:clamp(48px,7vw,76px);font-weight:900;line-height:1;letter-spacing:-.04em;background:linear-gradient(180deg,#fff,var(--acc));-webkit-background-clip:text;background-clip:text;color:transparent}
.hl .num span{color:var(--mute);font-size:14.5px;max-width:26ch}
.us{border-left:4px solid var(--warm);padding:4px 0 4px 14px;font-size:15.5px;font-weight:700;word-break:keep-all}
.us i{display:block;font-style:normal;font-size:12.5px;color:var(--warm);font-weight:800}
.hl .go{display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;font-size:14px;color:var(--mute)}
.hl .go b{color:var(--ink);background:var(--acc);color:#05101f;border-radius:999px;padding:7px 14px;font-size:14px}
h3.sec{font-size:24px;margin:42px 0 12px;font-weight:900;letter-spacing:-.02em}
h3.sec span{font-size:14px;color:var(--mute);font-weight:600;margin-left:8px}
.tabs{display:flex;gap:6px;flex-wrap:wrap;border-bottom:1px solid var(--line);margin-bottom:14px}
.tabs button{font:inherit;font-size:15px;font-weight:800;color:var(--mute);background:none;border:0;border-bottom:3px solid transparent;padding:10px 14px;min-height:44px;cursor:pointer}
.tabs button[aria-selected=true]{color:var(--ink);border-bottom-color:var(--tc)}
.tabs .n{font-size:12.5px;font-weight:600;margin-left:6px;color:var(--mute)}
.js .panel{display:none}.js .panel.on{display:grid}
.panel{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,340px),1fr));gap:12px}
.it{display:flex;flex-direction:column;gap:6px;padding:16px 18px;border-radius:16px;background:var(--card);border:1px solid var(--line);text-decoration:none}
.it:hover{border-color:rgba(255,255,255,.3)}
.it .r{display:flex;gap:10px;align-items:flex-start}
.it .r em{font-style:normal;font-weight:900;font-size:22px;line-height:1.1;color:var(--tc);min-width:1.1em}
.it h4{margin:0;font-size:17px;line-height:1.35;font-weight:800;word-break:keep-all}
.it p{margin:0;color:var(--mute);font-size:14.5px}
.it .us{font-size:14px;font-weight:600;border-left-width:3px;padding-left:10px}
.it .m{font-size:12.5px;color:var(--mute);margin-top:auto}
.rest summary{cursor:pointer;font-size:16px;font-weight:800;padding:14px 18px;border-radius:14px;background:var(--card);border:1px solid var(--line);list-style:none}
.rest summary::-webkit-details-marker{display:none}
.rest summary::after{content:" ▾";color:var(--mute)}
.rest[open] summary::after{content:" ▴"}
.bar{display:flex;flex-wrap:wrap;gap:8px;margin:14px 0}
.bar input{flex:1 1 240px;border-radius:12px}
.chip{font:inherit;font-size:13px;font-weight:600;color:var(--mute);background:transparent;border:1px solid var(--line);border-radius:999px;padding:5px 12px;min-height:34px;cursor:pointer}
.chip[aria-pressed=true]{color:#05101f;background:var(--semi);border-color:var(--semi)}
table{width:100%;border-collapse:collapse;font-size:14px}
td{padding:9px 8px 9px 0;border-bottom:1px solid var(--line);vertical-align:top}
td.a{white-space:nowrap;font-size:12.5px;font-weight:800}
td.a.ai{color:var(--ai)}td.a.semi{color:var(--semi)}
td a{text-decoration:none;font-weight:600}td a:hover{text-decoration:underline}
td .s{display:block;color:var(--mute);font-size:12.5px;font-weight:400}
td.d{white-space:nowrap;color:var(--mute);font-size:12.5px}
.cnt-n{color:var(--mute);font-size:13px;margin:4px 0}
footer{margin-top:40px;color:var(--mute);font-size:13px;border-top:1px solid var(--line);padding-top:12px}
.js .up{opacity:0;transform:translateY(16px);transition:opacity .6s,transform .7s cubic-bezier(.2,.8,.2,1);transition-delay:calc(var(--i,0)*90ms)}
.js .in .up,.js .up.in{opacity:1;transform:none}
.embed header .ctl,.embed footer{display:none}
@media(max-width:600px){td.d{display:none}.hl{padding:22px 20px;min-height:0}}
@media(prefers-reduced-motion:reduce){.up{opacity:1!important;transform:none!important;transition:none!important}}
"""

JS = r"""
{
const still=matchMedia('(prefers-reduced-motion: reduce)').matches;
document.documentElement.classList.add('js');
if(new URLSearchParams(location.search).get('embed')==='1')document.documentElement.classList.add('embed');
function count(el){const to=el.dataset.to||'',m=to.match(/^(\D*)([\d,]+(?:\.\d+)?)(.*)$/);if(!m||still){el.textContent=to;return}
 const n=parseFloat(m[2].replace(/,/g,'')),dec=(m[2].split('.')[1]||'').length,st=performance.now();
 (function f(now){const p=Math.min(1,(now-st)/1300),v=n*(1-Math.pow(1-p,4));
  el.textContent=m[1]+v.toLocaleString('ko-KR',{minimumFractionDigits:dec,maximumFractionDigits:dec})+m[3];if(p<1)requestAnimationFrame(f)})(st)}
const io=('IntersectionObserver' in window)?new IntersectionObserver(es=>es.forEach(x=>{if(x.isIntersecting){x.target.classList.add('in');
 x.target.querySelectorAll('.cnt').forEach(count);io.unobserve(x.target)}}),{threshold:.15}):null;
document.querySelectorAll('.reveal').forEach(s=>io?io.observe(s):(s.classList.add('in'),s.querySelectorAll('.cnt').forEach(count)));
const sel=document.getElementById('wk');if(sel)sel.onchange=()=>{location.href=sel.value};
const tabs=[...document.querySelectorAll('.tabs button')];
function tab(id){tabs.forEach(b=>b.setAttribute('aria-selected',b.dataset.t===id));
 document.querySelectorAll('.panel').forEach(p=>{const on=p.id==='p-'+id;p.classList.toggle('on',on);if(on){p.classList.remove('in');requestAnimationFrame(()=>p.classList.add('in'))}});
 try{localStorage.setItem('axw-tab',id)}catch(e){}}
tabs.forEach(b=>b.onclick=()=>tab(b.dataset.t));
tabs.forEach((b,i)=>b.onkeydown=ev=>{if(ev.key==='ArrowRight'||ev.key==='ArrowLeft'){const n=tabs[(i+(ev.key==='ArrowRight'?1:tabs.length-1))%tabs.length];n.focus();tab(n.dataset.t)}});
let first=tabs[0]&&tabs[0].dataset.t;try{const s=localStorage.getItem('axw-tab');if(s&&tabs.some(b=>b.dataset.t===s))first=s}catch(e){}
if(first)tab(first);
const rows=[...document.querySelectorAll('#rest tbody tr')],q=document.getElementById('q'),cn=document.getElementById('cn');
let app='all',tag='';
function filt(){const w=(q.value||'').trim().toLowerCase();let n=0;
 rows.forEach(r=>{const ok=(app==='all'||(app==='mi'?r.dataset.mi==='1':r.dataset.app===app))&&(!tag||(r.dataset.tags||'').split('|').includes(tag))&&(!w||r.textContent.toLowerCase().includes(w));
  r.hidden=!ok;if(ok)n++});cn.textContent=n+'건 보는 중'}
document.querySelectorAll('[data-app]').forEach(b=>{if(b.tagName!=='BUTTON')return;b.onclick=()=>{app=b.dataset.app;
 document.querySelectorAll('button[data-app]').forEach(x=>x.setAttribute('aria-pressed',x===b));filt()}});
document.querySelectorAll('button[data-tag]').forEach(b=>b.onclick=()=>{tag=tag===b.dataset.tag?'':b.dataset.tag;
 document.querySelectorAll('button[data-tag]').forEach(x=>x.setAttribute('aria-pressed',x.dataset.tag===tag));filt()});
if(q){q.oninput=filt;filt()}
}
"""


def _hl_html(h: dict, i: int) -> str:
    num = (f'<div class="num"><b class="cnt" data-to="{e(h["num"])}">{e(h["num"])}</b><span>{e(h.get("num_label"))}</span></div>'
           if h.get("num") else '<div class="num"></div>')
    us = f'<div class="us"><i>{e(h.get("for_us_label") or "우리에게")}</i>{e(h["for_us"])}</div>' if h.get("for_us") else ""
    srcs = ", ".join(h.get("sources", [])[:2])
    go = "1분 하이라이트 보기 →" if "feature/" in h["href"] else "카드뉴스로 보기 →"
    return (f'<a class="hl {e(h["app"])} up" style="--i:{i}" href="{e(h["href"])}">'
            f'<div class="k">{e(APP_NAME.get(h["app"], ""))} 하이라이트{(" · " + e(h["kicker"])) if h.get("kicker") else ""}</div>'
            f'<h2>{e(_clip(h["title"], 60))}</h2><p class="sub">{e(_clip(h.get("sub"), 110))}</p>{num}{us}'
            f'<div class="go"><span>{e(_clip(h.get("story"), 70))}{(" · " + e(srcs)) if srcs else ""}</span><b>{go}</b></div></a>')


TAB_COLOR = {"ai": "var(--ai)", "semi": "var(--semi)", "mi": "var(--mi)"}


def _row_html(r: dict, n: int, i: int) -> str:
    meta = " · ".join(x for x in [r.get("source") or "", f'보도 {r["n_sources"]}곳' if r.get("n_sources", 1) > 1 else "",
                                  r.get("date") or "", " ".join("#" + t for t in r.get("tags", []))] if x)
    us = f'<div class="us">{e(r["for_us"])}</div>' if r.get("for_us") else ""
    line = f'<p>{e(r["line"])}</p>' if r.get("line") and r["line"] != r["title"] else ""
    return (f'<a class="it up" style="--i:{i}" href="{safe_url(r.get("link"))}" target="_blank" rel="noopener" title="{e(r.get("orig_title"))}">'
            f'<div class="r"><em>{n}</em><h4>{e(_clip(r["title"], 80))}</h4></div>{line}{us}<div class="m">{e(meta)} ↗</div></a>')


def page(d: dict, weeks: list[tuple[str, str]], root: str = "") -> str:
    key = d["week"]
    opts = "".join(f'<option value="{root}{"index" if j == 0 else k}.html"{" selected" if k == key else ""}>{k} · {e(r)}</option>'
                   for j, (k, r) in enumerate(weeks))
    c = d["counts"]
    hls = "".join(_hl_html(h, i) for i, h in enumerate(d["highlights"]))
    tabs = "".join(f'<button role="tab" data-t="{t["id"]}" style="--tc:{TAB_COLOR[t["id"]]}" aria-selected="false" aria-controls="p-{t["id"]}">'
                   f'{e(t["name"])}<span class="n">{len(t["rows"])}</span></button>' for t in d["tabs"])
    panels = "".join(f'<div class="panel" role="tabpanel" id="p-{t["id"]}" style="--tc:{TAB_COLOR[t["id"]]}">'
                     + ("".join(_row_html(r, n, n) for n, r in enumerate(t["rows"], 1)) or '<p class="cnt-n">이번 주에는 모인 항목이 없어요.</p>')
                     + "</div>" for t in d["tabs"])
    tag_n: dict[str, int] = {}
    for r in d["rest"]:
        for t in r["tags"]:
            tag_n[t] = tag_n.get(t, 0) + 1
    tag_btns = "".join(f'<button class="chip" data-tag="{e(t)}" aria-pressed="false">#{e(t)} {n}</button>'
                       for t, n in sorted(tag_n.items(), key=lambda kv: -kv[1])[:16])
    rows = "".join(f'<tr data-app="{r["app"]}" data-mi="{1 if r["mi"] else 0}" data-tags="{e("|".join(r["tags"]))}">'
                   f'<td class="a {r["app"]}">{"계측·검사" if r["mi"] else APP_NAME[r["app"]]}</td>'
                   f'<td><a href="{safe_url(r["link"])}" target="_blank" rel="noopener">{e(_clip(r["title"], 140))}</a>'
                   f'<span class="s">{e(r["section"])} · {e(r.get("source") or "")}{(" · " + " ".join("#" + e(t) for t in r["tags"][:3])) if r["tags"] else ""}</span></td>'
                   f'<td class="d">{e(r["date"][5:].replace("-", "/"))}</td></tr>' for r in d["rest"])
    total = c.get("ai", 0) + c.get("semi", 0)
    return f"""<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>이번 주 AX·반도체 · {e(key)}</title><link rel="stylesheet" href="{FONT}"><style>{CSS}</style>
<script>document.documentElement.classList.add('js')</script></head>
<body><div class="wrap">
<header class="up in"><div class="t"><div class="kick">{e(key)} · {e(d.get("range", ""))}</div><h1>이번 주 AX·반도체</h1>
<div class="meta">AI·AX <b>{c.get("ai", 0)}</b>건 · 반도체 <b>{c.get("semi", 0)}</b>건 · 그중 계측·검사 <b>{c.get("mi", 0)}</b>건을 공개 출처에서 모았어요.</div></div>
<div class="ctl"><select id="wk" aria-label="주차 선택">{opts}</select>
<a class="btn" href="{root}brief/{e(key)}.html">월요일 브리핑</a><a class="btn" href="../">오늘 데일리</a></div></header>
<section class="reveal"><div class="hls">{hls or '<p class="cnt-n">이번 주 하이라이트가 아직 없어요.</p>'}</div></section>
<h3 class="sec">이번 주 핵심 5<span>누르면 원문이 새 창으로 열려요</span></h3>
<div class="tabs" role="tablist" aria-label="분야">{tabs}</div>
<section class="reveal">{panels}</section>
<h3 class="sec">나머지 목록<span>{len(d["rest"])}건 · 제목·출처·날짜</span></h3>
<details class="rest" id="rest"><summary>나머지 {len(d["rest"])}건 펼쳐 보기</summary>
<div class="bar"><input id="q" type="search" placeholder="제목·출처·태그 검색" aria-label="나머지 목록 검색">
<button class="chip" data-app="all" aria-pressed="true">전체</button><button class="chip" data-app="ai" aria-pressed="false">AI·AX</button>
<button class="chip" data-app="semi" aria-pressed="false">반도체</button><button class="chip" data-app="mi" aria-pressed="false">계측·검사</button></div>
<div class="bar" style="margin-top:0">{tag_btns}</div><div class="cnt-n" id="cn"></div>
<table><tbody>{rows}</tbody></table>
<p class="cnt-n">주차별 전체 목록: <a href="{root}ai/{e(key)}.html">AI·AX 주간 목록</a> · <a href="{root}semi/{e(key)}.html">반도체 주간 목록</a> · 카드뉴스: <a href="{root}ai/cards/{e(key)}.html">AI</a> · <a href="{root}semi/cards/{e(key)}.html">반도체</a></p></details>
<footer>공개 출처의 제목·요약과 원문 링크만 모았어요. 요약·'우리에게'·하이라이트 대본은 AI가 자동으로 쓴 글이라 틀릴 수 있으니 원문으로 확인해 주세요. 이번 주 전체 {total}건 · 매일 아침 갱신.
<br>데이터: <a href="{root}{e(key)}.json">{e(key)}.json</a> · <a href="{root}latest.json">latest.json</a></footer>
</div><script>{JS}</script></body></html>"""


def build(per_app: dict[str, dict]) -> None:
    keys = sorted({k for r in per_app.values() for k in r}, reverse=True)
    if not keys:
        return
    OUT.mkdir(parents=True, exist_ok=True)
    datas = [collect(per_app, k) for k in keys]
    weeks = [(d["week"], d.get("range", "")) for d in datas]
    for j, d in enumerate(datas):
        html = page(d, weeks)
        (OUT / f"{d['week']}.html").write_text(html, "utf-8")
        slim = {k: v for k, v in d.items() if k != "rest"}
        slim["rest"] = [{x: r[x] for x in ("app", "section", "title", "source", "date", "tags", "mi", "link")} for r in d["rest"]]
        txt = json.dumps(slim, ensure_ascii=False, indent=1)
        (OUT / f"{d['week']}.json").write_text(txt, "utf-8")
        if j == 0:
            (OUT / "index.html").write_text(html, "utf-8")
            (OUT / "latest.json").write_text(txt, "utf-8")
    print(f"[이번 주 한눈에] {len(datas)}주 → {OUT.relative_to(ROOT)}/index.html")
