"""이번 주 한눈에 (사내 링크로 여는 주간 페이지). AI·AX 와 반도체를 따로 둠.

docs/weekly/home/ai/      AI·AX 주간 페이지 (index.html = 최신 주, <주차>.html, <주차>.json, latest.json)
docs/weekly/home/semi/    반도체 주간 페이지 (같은 구성, 계측·검사 픽 포함)
docs/weekly/index.html    두 페이지로 가는 첫 화면 (아이콘 둘), weekly/latest.json = 두 앱 데이터를 합친 것

앱 페이지 구성 (한 화면에 많이, 촘촘하게)
1. 하이라이트: 주간 하이라이트(feature) 대본의 제목·요약·핵심 숫자·'우리에게'. 누르면 1분 하이라이트.
2. 이번 주 흐름 3줄 + 팀이 볼 것 한 줄 (카드 편집 결과)
3. 이번 주 핵심 10: 카드뉴스에 뽑힌 순, 한 줄 요약·'우리에게'
4. AI·AX: 써 볼 만한 AX 깃허브 / 반도체: 계측·검사 픽 (뉴스·논문, 볼 포인트)
5. 나머지 목록: 검색·섹션·태그로 거름

모델을 새로 부르지 않습니다. 카드 편집·하이라이트 대본·계측·검사 볼 포인트는 저장된 결과(edit_cache.json, feature JSON)만 씁니다.
"""
from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

from .axpick import LABEL as AX_LABEL
from .render import e, fmt_date, safe_url

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "weekly"
FONT = "https://cdn.jsdelivr.net/npm/pretendard@1.3.9/dist/web/variable/pretendardvariable-dynamic-subset.min.css"
TOP = 10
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
            "tags": (c.get("tags") or [])[:3], "link": it.get("orig") or it.get("link"), "kind": it.get("kind"),
            "cat": AX_LABEL.get(c.get("ax_cat")) if c.get("ax_cat") else None,
            "query": _query(it["title"]), "aa": _aa(it["title"]) if c.get("ax_cat") == "model" else None}


def _aa(title: str) -> dict | None:
    from . import aa
    r = aa.lookup(title)
    return {k: r[k] for k in ("name", "ii", "rank", "n")} if r else None


def _query(title: str) -> str | None:
    from .axpick import query
    return query(title)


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


def _rest(data: dict, app_id: str, shown: set[str]) -> list[dict]:
    from . import mi
    out, seen = [], set()
    for s in data["sections"]:
        for it in s["items"]:
            if it["id"] in shown or it["id"] in seen:
                continue
            seen.add(it["id"])
            out.append({"id": it["id"], "section": s["title"], "title": it["title"], "source": it.get("source"),
                        "date": (it.get("published") or "")[:10], "tags": it.get("tags") or [],
                        "mi": app_id == "semi" and mi.is_mi(it), "focus": it.get("focus") or 0, "link": it.get("link"),
                        "ko": _clip(it.get("ko_summary"), 90)})
    out.sort(key=lambda r: r["date"], reverse=True)
    out.sort(key=lambda r: -r["focus"])
    return out


def collect_app(per_app: dict[str, dict], app_id: str, key: str, latest: bool = False) -> dict | None:
    from . import mi, weekly
    from . import cards as cardmod
    from .feature import key_numbers
    if key not in per_app.get(app_id, {}):
        return None
    monday, data = per_app[app_id][key]
    cards = weekly.pick_with_images(data, False)
    ed = cardmod.enhance(cards, data["app"]["title"], weekly.EDIT_CACHE)  # 저장된 편집만 (모델 없으면)
    d: dict = {"app": app_id, "name": APP_NAME[app_id], "week": key, "monday": monday.isoformat(),
               "range": f"{monday:%Y.%m.%d} ~ {monday + timedelta(days=6):%m.%d}",
               "count": sum(len(s["items"]) for s in data["sections"]),
               "flow": ed.get("flow") or [], "for_team": ed.get("for_team"), "team_label": ed.get("team_label")}
    h = highlight(app_id, key, cards)
    if h:
        f = _feature(app_id, key) or {}
        h["numbers"] = key_numbers(f) if f else ([{"value": h["num"], "label": h.get("num_label") or ""}] if h.get("num") else [])
        h["summary"] = _clip(f.get("summary") or h.get("sub"), 200)
    d["highlight"] = h
    d["top"] = [card_row(c) for c in cards[:TOP]]
    shown = {r["id"] for r in d["top"]}
    if app_id == "ai":
        rows = weekly.ax_rows(data, False)
        d["ax"] = [{"id": r["item"]["id"], "kind": r["item"].get("kind"), "orig_title": r["item"]["title"], "title": r["item"]["title"], "what": _clip(r.get("what") or r["item"].get("ko_summary") or r["item"].get("summary"), 90),
                    "use": _clip(r.get("use"), 100), "stars": (r["item"].get("extra") or {}).get("stars"),
                    "source": r["item"].get("source"), "link": r["item"].get("link")} for r in rows]
        shown |= {r["item"]["id"] for r in rows}
    else:
        news, papers, angles = weekly.mi_parts(data, False)
        d["mi"] = mi_rows(news, papers, angles, [r["orig_title"] for r in d["top"][:5]])
        d["mi_count"] = len({it["id"] for s in data["sections"] for it in s["items"] if mi.is_mi(it)})
        shown |= {r["id"] for r in d["mi"]}
    # 반응·활용 (상위 항목만): Hacker News·GitHub 는 어디서나, Reddit·요약은 PC에서 (reactions.py)
    from . import reactions
    ents = list(d["top"])
    if d.get("ax"):
        ents += d["ax"]
    if h:
        hid = next((r["id"] for r in d["top"] if r["orig_title"] == h.get("story")), None)
        h["id"] = hid or "hl:" + __import__("hashlib").sha1(str(h.get("orig") or h.get("story")).encode()).hexdigest()[:16]
        if not hid:
            ents.append({"id": h["id"], "title": h.get("story") or "", "orig_title": h.get("story") or "", "link": h.get("orig"), "kind": "news",
                         "query": _query(h.get("story") or "")})
    # 영상 리뷰 대상 (이번 주 AI 페이지만): 하이라이트 → 새 모델 소식 → AX 깃허브 상위 3개
    if latest and app_id == "ai":
        for en in ents:
            if h and en["id"] == h["id"]:
                en["video"], en["video_rank"] = True, 0
            elif en.get("cat") == AX_LABEL.get("model"):
                en["video"], en["video_rank"] = True, 1
        for en in (d.get("ax") or [])[:3]:
            en["video"], en["video_rank"] = True, 2
    try:
        reactions.attach(ents, cardmod.READER_SEMI if app_id == "semi" else cardmod.READER)
    except Exception as ex:  # noqa: BLE001
        print(f"  [반응·활용 실패] {str(ex)[:120]}")
    if h:
        h["react"] = next((en.get("react") for en in ents if en["id"] == h["id"]), None)
    d["rest"] = _rest(data, app_id, shown)
    return d


# ---------------------------------------------------------------- 화면
CSS = r"""
:root{color-scheme:dark;--ink:#f2f6ff;--mute:#9fb0c8;--line:rgba(255,255,255,.12);--card:rgba(255,255,255,.045);
 --acc:#22d3ee;--warm:#ff7a1a;--bg1:#0b1f4d;--bg2:#03060d}
.ai{--acc:#a5b4fc;--bg1:#1f1b4d}
*{box-sizing:border-box;min-width:0}
body{margin:0;color:var(--ink);background:radial-gradient(120% 70% at 10% 0%,var(--bg1),var(--bg2) 70%) fixed;background-color:var(--bg2);
 font:15px/1.55 "Pretendard Variable",Pretendard,-apple-system,"Apple SD Gothic Neo","Malgun Gothic",sans-serif;-webkit-font-smoothing:antialiased;font-feature-settings:"tnum" 1;overflow-x:clip}
a{color:inherit}
.wrap{max-width:1280px;margin:0 auto;padding:18px 20px 50px}
header{display:flex;flex-wrap:wrap;align-items:flex-end;gap:10px 18px;margin-bottom:16px}
header .t{margin-right:auto}
.kick{font-size:13px;font-weight:700;color:var(--acc)}
h1{font-size:clamp(28px,4vw,44px);line-height:1.05;margin:4px 0;font-weight:900;letter-spacing:-.03em}
.meta{color:var(--mute);font-size:14px}.meta b{color:var(--ink)}
.ctl{display:flex;flex-wrap:wrap;gap:8px;align-items:center}
select,.btn,input{font:inherit;font-size:14px;color:var(--ink);background:rgba(255,255,255,.06);border:1px solid rgba(255,255,255,.22);border-radius:999px;padding:7px 13px;min-height:38px}
select option{color:#111}
.btn{text-decoration:none;font-weight:600;display:inline-flex;align-items:center}.btn:hover{background:rgba(255,255,255,.12)}
.btn.p{background:var(--acc);color:#05101f;border-color:var(--acc)}
:focus-visible{outline:2px solid var(--acc);outline-offset:2px}
.top{display:grid;grid-template-columns:minmax(0,1.35fr) minmax(0,1fr);gap:14px}
.hl{position:relative;display:flex;flex-direction:column;gap:10px;padding:20px 22px;border-radius:18px;text-decoration:none;overflow:hidden;
 background:linear-gradient(160deg,rgba(255,255,255,.09),rgba(255,255,255,.02));border:1px solid var(--line)}
.hl::before{content:"";position:absolute;inset:auto -25% -60% auto;width:65%;height:90%;border-radius:50%;background:var(--acc);opacity:.15;filter:blur(40px);pointer-events:none}
.hl .k{font-size:13px;font-weight:800;color:var(--acc)}
.hl h2{font-size:clamp(22px,2.6vw,32px);line-height:1.18;margin:0;font-weight:900;letter-spacing:-.03em;word-break:keep-all}
.hl .sum{color:#d5def0;margin:0;font-size:14.5px}
.kn{display:grid;grid-template-columns:repeat(auto-fit,minmax(120px,1fr));gap:8px}
.kn div{background:rgba(255,255,255,.06);border:1px solid var(--line);border-radius:12px;padding:8px 11px}
.kn b{display:block;font-size:clamp(22px,2.4vw,30px);font-weight:900;line-height:1.1;letter-spacing:-.03em;background:linear-gradient(180deg,#fff,var(--acc));-webkit-background-clip:text;background-clip:text;color:transparent}
.kn span{display:block;font-size:12px;color:var(--mute);line-height:1.35;margin-top:2px}
.us{border-left:3px solid var(--warm);padding:2px 0 2px 11px;font-size:14px;font-weight:600;word-break:keep-all}
.us i{display:block;font-style:normal;font-size:12px;color:var(--warm);font-weight:800}
.hl .go{display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;font-size:13px;color:var(--mute)}
.hl .go b{background:var(--acc);color:#05101f;border-radius:999px;padding:6px 13px;font-size:13.5px}
.panel{padding:16px 18px;border-radius:18px;background:var(--card);border:1px solid var(--line)}
.panel h3{margin:0 0 8px;font-size:15px;font-weight:800}
.flow{margin:0;padding:0;list-style:none;counter-reset:f}
.flow li{counter-increment:f;position:relative;padding:6px 0 6px 30px;border-bottom:1px solid var(--line);font-size:14.5px;font-weight:600}
.flow li::before{content:counter(f);position:absolute;left:0;top:7px;width:20px;height:20px;border-radius:50%;background:var(--acc);color:#05101f;font-size:12px;font-weight:900;text-align:center;line-height:20px}
.team{margin-top:10px}
h3.sec{font-size:20px;margin:26px 0 10px;font-weight:900;letter-spacing:-.02em}
h3.sec span{font-size:13px;color:var(--mute);font-weight:600;margin-left:8px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,380px),1fr));gap:8px}
.it{display:grid;grid-template-columns:26px minmax(0,1fr);gap:2px 8px;padding:11px 14px;border-radius:12px;background:var(--card);border:1px solid var(--line);text-decoration:none}
.it:hover{border-color:rgba(255,255,255,.32)}
.it em{grid-row:span 6;font-style:normal;font-weight:900;font-size:18px;line-height:1.2;color:var(--acc)}
.it h4{margin:0;font-size:15px;line-height:1.35;font-weight:800;word-break:keep-all}
.it p{margin:0;color:#c3cde0;font-size:13.5px}
.it .us{font-size:13px;margin-top:2px}
.it .m{font-size:12px;color:var(--mute)}
.it h4 a{text-decoration:none}.it h4 a:hover{text-decoration:underline}.hl h2 a{text-decoration:none}
.hl .go a.b{background:var(--acc);color:#05101f;border-radius:999px;padding:6px 13px;font-size:13.5px;font-weight:800;text-decoration:none}
.react{margin-top:6px;padding:7px 9px;border-radius:10px;background:rgba(255,255,255,.04);border:1px dashed rgba(255,255,255,.16);font-size:12.5px;display:grid;gap:3px}
.react .rh{color:var(--mute);font-weight:800;display:flex;flex-wrap:wrap;gap:4px 6px;align-items:center}
.rc{font-weight:700;color:var(--ink);text-decoration:none;border:1px solid var(--line);border-radius:999px;padding:0 7px;font-size:11.5px}
.rc:hover{border-color:var(--acc)}
.react .r1{font-weight:700}
.react .rl b{margin-right:6px;font-weight:800}.react .rl.u b{color:var(--acc)}.react .rl.p b{color:#86efac}.react .rl.n b{color:#fca5a5}
.aa{font-size:12.5px;margin-top:4px;color:var(--mute)}.aa a{color:var(--acc);font-weight:800}.aa b{color:inherit}.nw{font-size:11px;font-weight:800;color:#05101f;background:#86efac;border-radius:999px;padding:0 6px;margin-left:4px}
.react .yv{display:grid;gap:2px;padding-top:4px;border-top:1px solid rgba(255,255,255,.08)}.react .yv>a{font-weight:800;color:#fca5a5}.react .yv .s{color:var(--mute);font-size:11.5px}
.cat{display:inline-block;font-size:11.5px;font-weight:800;color:#05101f;background:var(--acc);border-radius:999px;padding:1px 8px;margin-right:6px;vertical-align:2px}
.ax td,.mi td{vertical-align:top}
table{width:100%;border-collapse:collapse;font-size:13.5px}
td{padding:7px 8px 7px 0;border-bottom:1px solid var(--line)}
td a{text-decoration:none;font-weight:700}td a:hover{text-decoration:underline}
td .s{display:block;color:var(--mute);font-size:12px;font-weight:400}
td .u{display:block;font-size:12.5px;margin-top:2px}td .u b{color:var(--warm);font-weight:800;margin-right:5px}
td.d{white-space:nowrap;color:var(--mute);font-size:12px;width:1%}
td.c{white-space:nowrap;font-size:12px;color:var(--acc);font-weight:800;width:1%}
.rest summary{cursor:pointer;font-size:15px;font-weight:800;padding:12px 16px;border-radius:12px;background:var(--card);border:1px solid var(--line);list-style:none}
.rest summary::-webkit-details-marker{display:none}
.rest summary::after{content:" ▾";color:var(--mute)}.rest[open] summary::after{content:" ▴"}
.bar{display:flex;flex-wrap:wrap;gap:6px;margin:10px 0}
.bar input{flex:1 1 240px;border-radius:10px}
.chip{font:inherit;font-size:12.5px;font-weight:600;color:var(--mute);background:transparent;border:1px solid var(--line);border-radius:999px;padding:4px 11px;min-height:32px;cursor:pointer}
.chip[aria-pressed=true]{color:#05101f;background:var(--acc);border-color:var(--acc)}
.cn{color:var(--mute);font-size:12.5px;margin:4px 0}
footer{margin-top:32px;color:var(--mute);font-size:12.5px;border-top:1px solid var(--line);padding-top:10px}
.pick{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,420px),1fr));gap:16px;margin-top:8px}
.door{display:flex;flex-direction:column;gap:12px;padding:26px;border-radius:22px;text-decoration:none;background:linear-gradient(160deg,rgba(255,255,255,.1),rgba(255,255,255,.02));border:1px solid var(--line);position:relative;overflow:hidden}
.door::before{content:"";position:absolute;inset:auto -20% -50% auto;width:60%;height:90%;border-radius:50%;background:var(--acc);opacity:.18;filter:blur(40px)}
.door .ic{width:64px;height:64px;border-radius:18px;background:var(--acc);display:grid;place-items:center;color:#05101f}
.door h2{margin:0;font-size:clamp(26px,3vw,36px);font-weight:900;letter-spacing:-.03em}
.door .hlt{font-size:17px;font-weight:800;word-break:keep-all}
.door ol{margin:0;padding-left:20px;color:#c3cde0;font-size:14px}
.door .go{margin-top:auto;align-self:flex-start;background:var(--acc);color:#05101f;border-radius:999px;padding:8px 16px;font-weight:800}
.js .up{opacity:0;transform:translateY(14px);transition:opacity .55s,transform .65s cubic-bezier(.2,.8,.2,1);transition-delay:calc(var(--i,0)*60ms)}
.js .in .up,.js .up.in{opacity:1;transform:none}
.embed header .ctl,.embed footer{display:none}
@media(max-width:860px){.top{grid-template-columns:1fr}td.d{display:none}}
@media(prefers-reduced-motion:reduce){.up{opacity:1!important;transform:none!important;transition:none!important}}
"""

JS = r"""
{
const still=matchMedia('(prefers-reduced-motion: reduce)').matches;
if(new URLSearchParams(location.search).get('embed')==='1')document.documentElement.classList.add('embed');
function count(el){const to=el.dataset.to||'',m=to.match(/^(\D*)([\d,]+(?:\.\d+)?)(.*)$/);if(!m||still){el.textContent=to;return}
 const n=parseFloat(m[2].replace(/,/g,'')),dec=(m[2].split('.')[1]||'').length,st=performance.now();
 (function f(now){const p=Math.min(1,(now-st)/1300),v=n*(1-Math.pow(1-p,4));
  el.textContent=m[1]+v.toLocaleString('ko-KR',{minimumFractionDigits:dec,maximumFractionDigits:dec})+m[3];if(p<1)requestAnimationFrame(f)})(st)}
const io=('IntersectionObserver' in window)?new IntersectionObserver(es=>es.forEach(x=>{if(x.isIntersecting){x.target.classList.add('in');
 x.target.querySelectorAll('.cnt').forEach(count);io.unobserve(x.target)}}),{threshold:.1}):null;
document.querySelectorAll('.reveal').forEach(s=>io?io.observe(s):(s.classList.add('in'),s.querySelectorAll('.cnt').forEach(count)));
const sel=document.getElementById('wk');if(sel)sel.onchange=()=>{location.href=sel.value};
const rows=[...document.querySelectorAll('#rest tbody tr')],q=document.getElementById('q'),cn=document.getElementById('cn');
let sec='',tag='',onlymi=false;
function filt(){const w=(q.value||'').trim().toLowerCase();let n=0;
 rows.forEach(r=>{const ok=(!sec||r.dataset.sec===sec)&&(!tag||(r.dataset.tags||'').split('|').includes(tag))&&(!onlymi||r.dataset.mi==='1')&&(!w||r.textContent.toLowerCase().includes(w));
  r.hidden=!ok;if(ok)n++});if(cn)cn.textContent=n+'건 보는 중'}
document.querySelectorAll('button[data-sec]').forEach(b=>b.onclick=()=>{sec=sec===b.dataset.sec?'':b.dataset.sec;
 document.querySelectorAll('button[data-sec]').forEach(x=>x.setAttribute('aria-pressed',x.dataset.sec===sec));filt()});
document.querySelectorAll('button[data-tag]').forEach(b=>b.onclick=()=>{tag=tag===b.dataset.tag?'':b.dataset.tag;
 document.querySelectorAll('button[data-tag]').forEach(x=>x.setAttribute('aria-pressed',x.dataset.tag===tag));filt()});
const mb=document.getElementById('onlymi');if(mb)mb.onclick=()=>{onlymi=!onlymi;mb.setAttribute('aria-pressed',onlymi);filt()};
if(q){q.oninput=filt;filt()}
}
"""

ICON = {"ai": '<svg width="34" height="34" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="5" cy="6" r="2"/><circle cx="19" cy="6" r="2"/><circle cx="12" cy="12" r="2.5"/><circle cx="5" cy="18" r="2"/><circle cx="19" cy="18" r="2"/><path d="M7 7l3 3.5M17 7l-3 3.5M7 17l3-3.5M17 17l-3-3.5"/></svg>',
        "semi": '<svg width="34" height="34" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><rect x="6" y="6" width="12" height="12" rx="2"/><rect x="9.5" y="9.5" width="5" height="5"/><path d="M9 3v3M15 3v3M9 18v3M15 18v3M3 9h3M3 15h3M18 9h3M18 15h3"/></svg>'}


def _head(title: str, cls: str = "") -> str:
    return (f'<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>{e(title)}</title><link rel="stylesheet" href="{FONT}"><style>{CSS}</style>'
            f"<script>document.documentElement.classList.add('js')</script></head><body class=\"{cls}\"><div class=\"wrap\">")


def _hl_html(h: dict | None, root: str) -> str:
    if not h:
        return '<div class="panel">이번 주 하이라이트가 아직 없어요.</div>'
    kn = "".join(f'<div><b class="cnt" data-to="{e(x["value"])}">{e(x["value"])}</b><span>{e(x["label"])}</span></div>' for x in h.get("numbers") or [])
    us = f'<div class="us"><i>{e(h.get("for_us_label") or "우리에게")}</i>{e(h["for_us"])}</div>' if h.get("for_us") else ""
    go = "1분 하이라이트 →" if "feature/" in h["href"] else "카드뉴스로 보기 →"
    srcs = ", ".join(h.get("sources", [])[:2])
    return (f'<div class="hl up"><div class="k">이번 주 하이라이트{(" · " + e(h["kicker"])) if h.get("kicker") else ""}</div>'
            f'<h2><a href="{root}{e(h["href"])}">{e(_clip(h["title"], 60))}</a></h2><p class="sum">{e(h.get("summary") or "")}</p>'
            + (f'<div class="kn">{kn}</div>' if kn else "") + us + _react_html(h.get("react"))
            + f'<div class="go"><span>{e(_clip(h.get("story"), 80))}{(" · " + e(srcs)) if srcs else ""}</span><a class="b" href="{root}{e(h["href"])}">{go}</a></div></div>')


def _react_html(rc: dict | None, full: bool = True) -> str:
    """반응·활용 칸: 언급량 칩 + (요약이 있으면) 좋은 점·아쉬운 점·활용."""
    from .reactions import chips
    if not rc:
        return ""
    ch = "".join(f'<a class="rc" href="{safe_url(u)}" target="_blank" rel="noopener">{e(t)}</a>' for t, u in chips(rc))
    s = rc.get("summary") or {}
    parts = []
    if s.get("one"):
        parts.append(f'<div class="r1">{e(s["one"])}</div>')
    if full:
        for key, lab, cls in (("uses", "활용", "u"), ("pos", "좋은 점", "p"), ("neg", "아쉬운 점", "n")):
            if s.get(key):
                parts.append(f'<div class="rl {cls}"><b>{lab}</b>{" · ".join(e(x) for x in s[key])}</div>')
    for v in (rc.get("yt_reviews") or [])[:2]:
        lines = "".join(f'<div class="rl {cls}"><b>{lab}</b>{" · ".join(e(x) for x in v[key])}</div>'
                        for key, lab, cls in (("how", "써 보니", "u"), ("pros", "장점", "p"), ("cons", "단점", "n")) if v.get(key))
        parts.append(f'<div class="yv"><a href="{safe_url(v["url"])}" target="_blank" rel="noopener">▶ {e(_clip(v.get("title"), 70))}</a>'
                     f'<span class="s">{e(v.get("channel") or "")}{(" · " + e(v["what"])) if v.get("what") else ""}</span>{lines if full else ""}</div>')
    if not ch and not parts:
        return ""
    return f'<div class="react"><div class="rh">반응·활용 {ch}</div>{"".join(parts)}</div>'


def _row_html(r: dict, n: int) -> str:
    meta = " · ".join(x for x in [r.get("source") or "", f'보도 {r["n_sources"]}곳' if r.get("n_sources", 1) > 1 else "",
                                  r.get("date") or "", " ".join("#" + t for t in r.get("tags", []))] if x)
    us = f'<div class="us">{e(r["for_us"])}</div>' if r.get("for_us") else ""
    line = f'<p>{e(r["line"])}</p>' if r.get("line") and r["line"] != r["title"] else ""
    return (f'<div class="it up" style="--i:{n}"><em>{n}</em>'
            f'<h4>{("<span class=cat>" + e(r["cat"]) + "</span>") if r.get("cat") else ""}<a href="{safe_url(r.get("link"))}" target="_blank" rel="noopener" title="{e(r.get("orig_title"))}">{e(_clip(r["title"], 80))}</a></h4>'
            f'{line}{us}{_aa_html(r.get("aa"))}<div class="m">{e(meta)}</div>{_react_html(r.get("react"))}</div>')


def _aa_html(a: dict | None) -> str:
    if not a:
        return ""
    from .aa import SITE
    return (f'<div class="aa"><a href="{SITE}" target="_blank" rel="noopener">Artificial Analysis</a> '
            f'{e(a["name"])} · 지능 지수 <b>{e(a["ii"])}</b> · {e(a["n"])}개 중 <b>{e(a["rank"])}위</b></div>')


def _aa_board() -> str:
    from . import aa
    rows = aa.top(8)
    if not rows:
        return ""
    trs = "".join(f'<tr><td class="c">{r["rank"]}</td><td>{e(r["name"])}{" <span class=nw>새</span>" if r.get("new") else ""}'
                  f'<span class="s">{e(r["creator"])}{(" · " + e(r["release"])) if r.get("release") else ""}</span></td>'
                  f'<td class="c"><b>{e(r["ii"])}</b></td></tr>' for r in rows)
    return (f'<h3 class="sec">모델 순위<span>Artificial Analysis 지능 지수 · {e(aa.as_of())} 기준 · 새 = 최근 30일 출시</span></h3>'
            f'<div class="panel ax reveal"><table><tbody>{trs}</tbody></table>'
            f'<p class="cn">출처: <a href="{aa.SITE}" target="_blank" rel="noopener">Artificial Analysis</a></p></div>')


def page_app(d: dict, weeks: list[tuple[str, str]], other: str | None) -> str:
    app_id, key = d["app"], d["week"]
    up2 = "../../"  # docs/weekly/home/<앱>/ → docs/weekly/
    opts = "".join(f'<option value="{"index" if j == 0 else k}.html"{" selected" if k == key else ""}>{k} · {e(r)}</option>'
                   for j, (k, r) in enumerate(weeks))
    flow = d.get("flow") or []
    side = ""
    if flow or d.get("for_team"):
        side = ('<div class="panel up"><h3>이번 주 흐름</h3><ol class="flow">' + "".join(f"<li>{e(x)}</li>" for x in flow) + "</ol>"
                + (f'<div class="us team"><i>{e(d.get("team_label") or "우리 팀이 해 볼 것")}</i>{e(d["for_team"])}</div>' if d.get("for_team") else "")
                + "</div>")
    else:
        side = '<div class="panel up"><h3>이번 주 흐름</h3><p class="cn">흐름 정리가 아직 없어요.</p></div>'
    top = "".join(_row_html(r, n) for n, r in enumerate(d["top"], 1))
    extra = ""
    if app_id == "ai" and d.get("ax"):
        rows = "".join(f'<tr><td><a href="{safe_url(r["link"])}" target="_blank" rel="noopener">{e(_clip(r["title"], 60))}</a>'
                       f'<span class="s">{e(r.get("source") or "")}{(" · ★" + e(r["stars"])) if r.get("stars") else ""}</span>'
                       f'<span class="u">{e(r["what"])}</span>{("<span class=u><b>우리 팀</b>" + e(r["use"]) + "</span>") if r.get("use") else ""}{_react_html(r.get("react"))}</td></tr>'
                       for r in d["ax"])
        extra = _aa_board() + f'<h3 class="sec">써 볼 만한 AX 깃허브<span>{len(d["ax"])}개 · 업무 자동화·에이전트·MCP</span></h3><div class="panel ax reveal"><table><tbody>{rows}</tbody></table></div>'
    if app_id == "semi" and d.get("mi"):
        rows = "".join(f'<tr><td class="c">{"논문" if r.get("kind") in ("paper", "patent") else "뉴스"}</td>'
                       f'<td><a href="{safe_url(r["link"])}" target="_blank" rel="noopener">{e(_clip(r["title"], 100))}</a>'
                       f'<span class="s">{e(r.get("source") or "")} · {e(r.get("date") or "")}{(" · " + " ".join("#" + e(t) for t in r["tags"])) if r.get("tags") else ""}</span>'
                       f'{("<span class=u>" + e(r["line"]) + "</span>") if r.get("line") else ""}'
                       f'{("<span class=u><b>볼 포인트</b>" + e(r["for_us"]) + "</span>") if r.get("for_us") else ""}</td></tr>'
                       for r in d["mi"])
        extra = f'<h3 class="sec">계측·검사 픽<span>이번 주 계측·검사 관련 {d.get("mi_count", 0)}건 중</span></h3><div class="panel mi reveal"><table><tbody>{rows}</tbody></table></div>'
    secs: dict[str, int] = {}
    tag_n: dict[str, int] = {}
    for r in d["rest"]:
        secs[r["section"]] = secs.get(r["section"], 0) + 1
        for t in r["tags"]:
            tag_n[t] = tag_n.get(t, 0) + 1
    sec_btns = "".join(f'<button class="chip" data-sec="{e(s)}" aria-pressed="false">{e(s)} {n}</button>' for s, n in secs.items())
    tag_btns = "".join(f'<button class="chip" data-tag="{e(t)}" aria-pressed="false">#{e(t)} {n}</button>'
                       for t, n in sorted(tag_n.items(), key=lambda kv: -kv[1])[:14])
    mi_btn = '<button class="chip" id="onlymi" aria-pressed="false">계측·검사만</button>' if app_id == "semi" else ""
    rows = "".join(f'<tr data-sec="{e(r["section"])}" data-mi="{1 if r["mi"] else 0}" data-tags="{e("|".join(r["tags"]))}">'
                   f'<td><a href="{safe_url(r["link"])}" target="_blank" rel="noopener">{e(_clip(r["title"], 140))}</a>'
                   f'<span class="s">{e(r["section"])} · {e(r.get("source") or "")}{(" · " + " ".join("#" + e(t) for t in r["tags"][:3])) if r["tags"] else ""}</span>'
                   f'{("<span class=u>" + e(r["ko"]) + "</span>") if r.get("ko") else ""}</td>'
                   f'<td class="d">{e(r["date"][5:].replace("-", "/"))}</td></tr>' for r in d["rest"])
    other_btn = (f'<a class="btn" href="../{other}/">{APP_NAME[other]} 페이지 →</a>' if other else "")
    return (_head(f'이번 주 {d["name"]} · {key}', "ai" if app_id == "ai" else "")
            + f'<header class="up in"><div class="t"><div class="kick">{e(key)} · {e(d["range"])}</div><h1>이번 주 {e(d["name"])}</h1>'
            f'<div class="meta">공개 출처에서 <b>{d["count"]}</b>건 모음 · 하이라이트 1 · 핵심 {len(d["top"])} · 나머지 {len(d["rest"])}</div></div>'
            f'<div class="ctl"><select id="wk" aria-label="주차 선택">{opts}</select>{other_btn}'
            f'<a class="btn" href="{up2}{app_id}/cards/{e(key)}.html">카드뉴스</a><a class="btn" href="{up2}brief/{e(key)}.html">월요일 브리핑</a></div></header>'
            f'<section class="top reveal">{_hl_html(d.get("highlight"), up2)}{side}</section>'
            f'<h3 class="sec">이번 주 핵심 {len(d["top"])}<span>{"새 모델 · 대기업 AX 사례 · 반도체 AX 사례를 먼저 골라요. " if app_id == "ai" else ""}누르면 원문이 새 창으로 열려요</span></h3><section class="grid reveal">{top}</section>'
            + extra
            + f'<h3 class="sec">나머지 목록<span>{len(d["rest"])}건</span></h3>'
            f'<details class="rest" id="rest"><summary>나머지 {len(d["rest"])}건 펼쳐 보기 (검색·섹션·태그로 거르기)</summary>'
            f'<div class="bar"><input id="q" type="search" placeholder="제목·출처·태그 검색" aria-label="나머지 목록 검색">{mi_btn}</div>'
            f'<div class="bar" style="margin-top:0">{sec_btns}</div><div class="bar" style="margin-top:0">{tag_btns}</div><div class="cn" id="cn"></div>'
            f'<table><tbody>{rows}</tbody></table></details>'
            f'<footer>공개 출처의 제목·요약과 원문 링크만 모았어요. 요약·\'우리에게\'·하이라이트는 AI가 자동으로 쓴 글이라 틀릴 수 있으니 원문으로 확인해 주세요. 매일 아침 갱신.'
            f'<br>데이터: <a href="{e(key)}.json">{e(key)}.json</a> · <a href="latest.json">latest.json</a> · <a href="{up2}{app_id}/{e(key)}.html">주간 전체 목록</a></footer>'
            f'</div><script>{JS}</script></body></html>')


def page_doors(key: str, rng: str, apps: dict[str, dict], weeks: list[tuple[str, str]]) -> str:
    opts = "".join(f'<option value="{"index" if j == 0 else k}.html"{" selected" if k == key else ""}>{k} · {e(r)}</option>'
                   for j, (k, r) in enumerate(weeks))
    doors = []
    for app_id in ("ai", "semi"):
        d = apps.get(app_id)
        if not d:
            continue
        href = f'home/{app_id}/{"" if key == weeks[0][0] else key + ".html"}'
        h = d.get("highlight") or {}
        tops = "".join(f"<li>{e(_clip(r['title'], 50))}</li>" for r in d["top"][:3])
        doors.append(f'<a class="door up {"ai" if app_id == "ai" else ""}" href="{href}"><div class="ic">{ICON[app_id]}</div>'
                     f'<h2>이번 주 {APP_NAME[app_id]}</h2><div class="meta">{d["count"]}건 · 핵심 {len(d["top"])}</div>'
                     + (f'<div class="hlt">{e(_clip(h.get("title"), 50))}</div>' if h.get("title") else "")
                     + f'<ol>{tops}</ol><span class="go">{APP_NAME[app_id]} 페이지 열기 →</span></a>')
    return (_head(f"이번 주 AX·반도체 · {key}")
            + f'<header class="up in"><div class="t"><div class="kick">{e(key)} · {e(rng)}</div><h1>이번 주 AX·반도체</h1>'
            f'<div class="meta">보고 싶은 분야를 고르세요. 두 페이지 모두 매일 아침 갱신돼요.</div></div>'
            f'<div class="ctl"><select id="wk" aria-label="주차 선택">{opts}</select><a class="btn" href="brief/{e(key)}.html">월요일 브리핑</a><a class="btn" href="../">오늘 데일리</a></div></header>'
            f'<section class="pick reveal">{"".join(doors)}</section>'
            f'<footer>사내 링크에는 AI·AX <code>weekly/home/ai/</code>, 반도체 <code>weekly/home/semi/</code> 를 각각 걸면 돼요. 데이터: <a href="latest.json">latest.json</a></footer>'
            f'</div><script>{JS}</script></body></html>')


def _slim(d: dict) -> dict:
    out = {k: v for k, v in d.items() if k != "rest"}
    out["rest"] = [{x: r[x] for x in ("section", "title", "source", "date", "tags", "mi", "link")} for r in d["rest"]]
    return out


def build(per_app: dict[str, dict]) -> None:
    keys = sorted({k for r in per_app.values() for k in r}, reverse=True)
    if not keys:
        return
    OUT.mkdir(parents=True, exist_ok=True)
    per_week = {k: {a: collect_app(per_app, a, k, k == keys[0]) for a in ("ai", "semi")} for k in keys}
    for app_id in ("ai", "semi"):
        aw = [(k, per_week[k][app_id]["range"]) for k in keys if per_week[k].get(app_id)]
        out = OUT / "home" / app_id
        out.mkdir(parents=True, exist_ok=True)
        other = "semi" if app_id == "ai" else "ai"
        for j, (k, _) in enumerate(aw):
            d = per_week[k][app_id]
            html = page_app(d, aw, other)
            txt = json.dumps(_slim(d), ensure_ascii=False, indent=1)
            (out / f"{k}.html").write_text(html, "utf-8")
            (out / f"{k}.json").write_text(txt, "utf-8")
            if j == 0:
                (out / "index.html").write_text(html, "utf-8")
                (out / "latest.json").write_text(txt, "utf-8")
    weeks = []
    for k in keys:
        d0 = next((d for d in per_week[k].values() if d), None)
        weeks.append((k, d0["range"] if d0 else ""))
    for j, (k, rng) in enumerate(weeks):
        apps = {a: d for a, d in per_week[k].items() if d}
        html = page_doors(k, rng, apps, weeks)
        (OUT / f"{k}.html").write_text(html, "utf-8")
        combined = json.dumps({"week": k, "range": rng, **{a: _slim(d) for a, d in apps.items()}}, ensure_ascii=False, indent=1)
        (OUT / f"{k}.json").write_text(combined, "utf-8")
        if j == 0:
            (OUT / "index.html").write_text(html, "utf-8")
            (OUT / "latest.json").write_text(combined, "utf-8")
    print(f"[이번 주 한눈에] {len(keys)}주 → docs/weekly/home/ai/, home/semi/, 첫 화면 docs/weekly/index.html")
