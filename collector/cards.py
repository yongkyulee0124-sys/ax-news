"""이번 주 핵심을 카드뉴스처럼 한 장씩 넘겨 보는 화면.

  docs/weekly/<앱>/cards/<주차>.html, cards/index.html   앱별 카드 (최신 주 = index)
  docs/weekly/brief/<주차>.html, brief/index.html         월요일 브리핑: AI + 반도체 카드를 한 번에

카드 고르는 기준 (pick_cards)
  1. 같은 사건을 다룬 기사는 제목이 대표 기사와 비슷하면 한 장으로 묶고 '관련 보도 N곳'으로 표시
  2. 점수 = 관심 태그 점수(focus) + 일별 '오늘의 핵심'에 올랐던 항목 가산 + 여러 곳이 보도한 사건 가산
  3. 한 섹션에서 최대 PER_SECTION 장, 논문·오픈소스는 KIND_CAP 장까지, 앱마다 최대 CARDS 장
화면: 손가락으로 밀거나 ← → 키, 화면 양옆 버튼으로 넘김. 카드마다 원문 링크와 주간 목록 링크.
외부 패키지·CDN 없음.
"""
from __future__ import annotations

import re
from datetime import date, timedelta

from .render import e, fmt_date, safe_url

CARDS = 10
PER_SECTION = 3
KIND_CAP = {"paper": 4, "repo": 2}  # 논문·오픈소스가 카드를 다 차지하지 않게
SIMILAR = 0.33  # 제목 유사도(0~1). 대표 기사와 이 값 이상이면 같은 사건으로 봄
# 거의 모든 제목에 나와 유사도를 부풀리는 말 (비교할 때만 뺌)
COMMON = ("반도체", "삼성전자", "sk하이닉스", "하이닉스", "속보", "종합", "단독", "특징주", "분석", "인터뷰")
EN_STOP = {"the", "and", "for", "with", "from", "into", "its", "new", "semiconductor", "semiconductors", "chip", "chips",
           "launches", "announces", "market", "industry"}
WORD_SIMILAR = 0.5  # 영어 제목 단어 겹침 기준
# 고른 카드끼리 같은 회사·사건이 또 나오지 않게 볼 때, 겹쳐도 무시하는 흔한 말
KO_STOP = {"검사장비", "공급계약", "후공정", "데이터센터", "에이전트", "파운드리", "투자", "규모", "계약", "공급", "수주", "확대"}
SUMMARY_CHARS = 260
KIND_LABEL = {"news": "뉴스", "paper": "논문", "repo": "오픈소스", "patent": "특허", "community": "커뮤니티"}


def _norm(t: str) -> str:
    t = re.sub(r"\[[^\]]*\]|\([^)]*\)", " ", (t or "").lower())
    t = re.sub(r"[^0-9a-z가-힣 ]", " ", t)
    for w in COMMON:
        t = t.replace(w, " ")
    return t


def _bigrams(t: str) -> set[str]:
    c = t.replace(" ", "")
    return {c[i:i + 2] for i in range(len(c) - 1)}


def _jac(A: set, B: set) -> float:
    return len(A & B) / len(A | B) if A and B else 0.0


def _same(a: str, b: str) -> bool:
    """두 제목이 같은 사건인지: 한글 제목은 글자 쌍이 많이 겹치면, 영어 제목은 핵심 단어가 반 이상 겹치면."""
    na, nb = _norm(a), _norm(b)
    hangul = re.search(r"[가-힣]", na) and re.search(r"[가-힣]", nb)
    if hangul and _jac(_bigrams(na), _bigrams(nb)) >= SIMILAR:  # 영어끼리는 글자 쌍이 우연히 많이 겹쳐서 단어로만 비교
        return True
    wa = {w for w in na.split() if len(w) > 2 and w.isascii() and w not in EN_STOP}
    wb = {w for w in nb.split() if len(w) > 2 and w.isascii() and w not in EN_STOP}
    return len(wa) >= 3 and len(wb) >= 3 and _jac(wa, wb) >= WORD_SIMILAR


def _related(a: str, b: str) -> bool:
    """고른 카드끼리 겹침 검사: 같은 고유명사(한글 3자 이상)를 나눠 갖고 글자도 꽤 겹치면 같은 이야기로 봄."""
    na, nb = _norm(a), _norm(b)
    ka = {w for w in re.findall(r"[가-힣a-z0-9]{3,}", na) if re.search(r"[가-힣]", w) and w not in KO_STOP}
    kb = {w for w in re.findall(r"[가-힣a-z0-9]{3,}", nb) if re.search(r"[가-힣]", w) and w not in KO_STOP}
    return bool(ka & kb) and _jac(_bigrams(na), _bigrams(nb)) >= 0.2


def pick_cards(week: dict, limit: int = CARDS) -> list[dict]:
    """주간 데이터(merge_week 결과) → 카드 목록. 카드 = {item, section, related:[item...], score}."""
    hl = set(week.get("highlights", []))

    def item_score(it):
        return (it.get("focus") or 0) * 3 + (5 if it["id"] in hl else 0)

    entries = [(s, it) for s in week["sections"] for it in s["items"]]
    entries.sort(key=lambda en: (item_score(en[1]), en[1].get("published") or ""), reverse=True)
    # 같은 사건 묶기: 점수 높은 기사부터 '대표'가 되고, 대표와 제목이 비슷한 기사만 붙음 (줄줄이 엮이지 않게)
    groups: list[list[tuple[dict, dict]]] = []
    for en in entries:
        for g in groups:
            if g[0][1].get("kind") == en[1].get("kind") and _same(g[0][1]["title"], en[1]["title"]):
                g.append(en)
                break
        else:
            groups.append([en])

    def item_score(it):
        return (it.get("focus") or 0) * 3 + (5 if it["id"] in hl else 0)

    cards = []
    for members in groups:
        members.sort(key=lambda en: (item_score(en[1]), len(en[1].get("summary") or ""), en[1].get("published") or ""), reverse=True)
        sec, rep = members[0]
        # 대표 항목에 요약이 없으면 요약 있는 같은 사건 기사로 보충
        summary = rep.get("ko_summary") or rep.get("summary") or next((m.get("summary") for _, m in members if m.get("summary")), "")
        sources = []
        for _, m in members:
            if m.get("source") and m["source"] not in sources:
                sources.append(m["source"])
        score = max(item_score(m) for _, m in members) + min(len(sources) - 1, 5) * 2  # 여러 곳이 다룬 사건일수록 위로
        tags = []
        for _, m in members:
            tags += [t for t in m.get("tags", []) if t not in tags]
        cards.append({"item": rep, "section": sec, "related": [m for _, m in members[1:]], "sources": sources,
                      "summary": summary, "tags": tags[:4], "score": score})
    cards.sort(key=lambda c: (c["score"], c["item"].get("published") or ""), reverse=True)
    out, per = [], {}
    for c in cards:
        if c["score"] <= 0 and len(out) >= 3:
            break
        sid = c["section"]["id"]
        if per.get(sid, 0) >= PER_SECTION:
            continue
        kind = c["item"].get("kind")
        if kind in KIND_CAP and sum(1 for o in out if o["item"].get("kind") == kind) >= KIND_CAP[kind]:
            continue
        if any(_related(c["item"]["title"], o["item"]["title"]) for o in out):
            continue
        per[sid] = per.get(sid, 0) + 1
        out.append(c)
        if len(out) >= limit:
            break
    out.sort(key=lambda c: c["item"].get("kind") != "news")  # 뉴스 먼저, 그다음 논문·오픈소스 (안에서는 점수 순 유지)
    return out


CARD_CSS = """
:root{--bg:#0d0f13;--fg:#f1f3f6;--muted:#a3abb8;--card:#181b22;--line:#2a2f3a}
@media (prefers-color-scheme:light){:root{--bg:#eef0f4;--fg:#14161a;--muted:#5d6470;--card:#fff;--line:#e2e5ea}}
*{box-sizing:border-box}html,body{margin:0;height:100%;background:var(--bg);color:var(--fg);
 font:15px/1.55 -apple-system,BlinkMacSystemFont,"Segoe UI","Malgun Gothic","Apple SD Gothic Neo",sans-serif}
a{color:inherit}
.top{display:flex;justify-content:space-between;align-items:center;gap:8px;padding:10px 16px;font-size:13px;color:var(--muted)}
.top b{color:var(--fg);font-size:15px}.top select{font:inherit;background:var(--card);color:var(--fg);border:1px solid var(--line);border-radius:8px;padding:3px 6px}
.deck{display:flex;overflow-x:auto;scroll-snap-type:x mandatory;scroll-behavior:smooth;gap:0;height:calc(100% - 92px);scrollbar-width:none}
.deck::-webkit-scrollbar{display:none}
.slot{flex:0 0 100%;scroll-snap-align:center;display:flex;align-items:center;justify-content:center;padding:6px 14px}
.card{position:relative;width:min(100%,460px);height:min(100%,600px);aspect-ratio:4/5;background:var(--card);border:1px solid var(--line);
 border-radius:22px;padding:26px 24px 20px;display:flex;flex-direction:column;box-shadow:0 10px 30px rgba(0,0,0,.25);overflow:hidden}
.card::before{content:"";position:absolute;left:0;top:0;right:0;height:6px;background:var(--acc)}
.no{font-size:13px;font-weight:700;color:var(--acc);letter-spacing:.04em}
.chips{display:flex;gap:6px;flex-wrap:wrap;margin:8px 0 12px}
.chip{font-size:11.5px;border:1px solid var(--line);border-radius:999px;padding:1px 9px;color:var(--muted)}
.chip.k{background:var(--acc);border-color:var(--acc);color:#fff}
.ttl{font-size:clamp(19px,4.6vw,24px);line-height:1.35;font-weight:800;margin:0 0 10px;word-break:keep-all;overflow-wrap:anywhere}
.src{font-size:12.5px;color:var(--muted);margin-bottom:12px}
.sum{font-size:14.5px;line-height:1.65;color:var(--fg);opacity:.9;flex:1;overflow:hidden;display:-webkit-box;-webkit-line-clamp:8;-webkit-box-orient:vertical}
.rel{font-size:12px;color:var(--muted);margin:10px 0 0}
.acts{display:flex;gap:8px;margin-top:14px}
.btn{flex:1;text-align:center;text-decoration:none;font-size:13.5px;font-weight:600;padding:10px 8px;border-radius:12px;border:1px solid var(--line)}
.btn.p{background:var(--acc);border-color:var(--acc);color:#fff}
.cover{justify-content:center;background:linear-gradient(160deg,var(--acc),#111827)!important;color:#fff;border:0}
.cover::before{display:none}.cover .k1{font-size:14px;opacity:.85}.cover h1{font-size:clamp(28px,7vw,38px);line-height:1.2;margin:10px 0 12px;font-weight:900}
.cover .k2{font-size:15px;opacity:.9}.cover .chip{color:#fff;border-color:rgba(255,255,255,.5)}
.cover .hint{position:absolute;bottom:20px;left:24px;right:24px;font-size:12.5px;opacity:.75}
.end h2{font-size:22px;margin:0 0 14px}.end a.btn{display:block;margin:8px 0;flex:none}
.nav{position:fixed;top:50%;transform:translateY(-50%);width:44px;height:44px;border-radius:50%;border:1px solid var(--line);background:var(--card);
 color:var(--fg);font-size:20px;cursor:pointer;display:flex;align-items:center;justify-content:center;opacity:.85;z-index:2}
.nav:disabled{opacity:.2}.nav.l{left:max(8px,calc(50% - 300px))}.nav.r{right:max(8px,calc(50% - 300px))}
@media (max-width:640px){.nav{display:none}}
.foot{display:flex;justify-content:center;align-items:center;gap:10px;height:40px;font-size:12.5px;color:var(--muted)}
.dots{display:flex;gap:5px}.dots i{width:6px;height:6px;border-radius:3px;background:var(--line);transition:all .2s}.dots i.on{width:18px;background:var(--acc)}
body.embed .top{display:none}body.embed .deck{height:calc(100% - 40px)}
"""

CARD_JS = """
(function(){var d=document.getElementById('deck'),slots=[].slice.call(d.children),dots=document.getElementById('dots'),cnt=document.getElementById('cnt'),
 l=document.getElementById('prev'),r=document.getElementById('next'),cur=0;
 if(new URLSearchParams(location.search).get('embed')==='1')document.body.classList.add('embed');
 slots.forEach(function(){dots.appendChild(document.createElement('i'))});
 function set(i){cur=i;[].forEach.call(dots.children,function(x,k){x.classList.toggle('on',k===i)});cnt.textContent=(i+1)+' / '+slots.length;
  l.disabled=i===0;r.disabled=i===slots.length-1;if(history.replaceState)history.replaceState(null,'','#'+(i+1));}
 function go(i){i=Math.max(0,Math.min(slots.length-1,i));d.scrollTo({left:slots[i].offsetLeft-d.offsetLeft,behavior:'smooth'});set(i);}
 var t;d.addEventListener('scroll',function(){clearTimeout(t);t=setTimeout(function(){set(Math.round(d.scrollLeft/d.clientWidth))},80)});
 l.onclick=function(){go(cur-1)};r.onclick=function(){go(cur+1)};
 document.addEventListener('keydown',function(ev){if(ev.target.tagName==='SELECT')return;if(ev.key==='ArrowRight'||ev.key===' '){ev.preventDefault();go(cur+1)}if(ev.key==='ArrowLeft'){ev.preventDefault();go(cur-1)}});
 var s=document.getElementById('wk');if(s)s.onchange=function(){location.href=s.value};
 var h=parseInt((location.hash||'').slice(1),10);setTimeout(function(){if(h>1){d.style.scrollBehavior='auto';go(h-1);d.style.scrollBehavior='';}else set(0)},30);
})();
"""


def _news_card(n: int, total: int, c: dict, accent: str, list_href: str) -> str:
    it = c["item"]
    kind = KIND_LABEL.get(it.get("kind"), it.get("kind") or "")
    summ = c["summary"] or ""
    if len(summ) > SUMMARY_CHARS:
        summ = summ[:SUMMARY_CHARS].rstrip() + "…"
    chips = f'<span class="chip k">{e(c["section"]["title"])}</span><span class="chip">{e(kind)}</span>' + "".join(
        f'<span class="chip">#{e(t)}</span>' for t in c["tags"])
    when = fmt_date(it.get("published"))
    rel = ""
    if len(c["sources"]) > 1:
        others = c["sources"][1:5]
        rel = f'<div class="rel">관련 보도 {len(c["sources"])}곳 · {e(", ".join(others))}{" 외" if len(c["sources"]) > 5 else ""}</div>'
    return (f'<div class="slot"><article class="card" style="--acc:{e(accent)}"><div class="no">{n:02d} / {total:02d}</div>'
            f'<div class="chips">{chips}</div><h2 class="ttl">{e(it["title"])}</h2>'
            f'<div class="src">{e(it.get("source"))}{" · " + e(when) if when else ""}</div>'
            f'<div class="sum">{e(summ) if summ else "<span style=opacity:.6>요약이 없는 기사예요. 원문에서 확인해 주세요.</span>"}</div>{rel}'
            f'<div class="acts"><a class="btn p" href="{safe_url(it.get("link"))}" target="_blank" rel="noopener">원문 보기 ↗</a>'
            f'<a class="btn" href="{e(list_href)}#{e(c["section"]["id"])}">이번 주 목록</a></div></article></div>')


def _cover(kicker: str, title: str, sub: str, tags: list[str], accent: str, hint: str = "옆으로 넘겨 보세요 →") -> str:
    chips = "".join(f'<span class="chip">#{e(t)}</span>' for t in tags[:6])
    return (f'<div class="slot"><article class="card cover" style="--acc:{e(accent)}"><div class="k1">{e(kicker)}</div>'
            f'<h1>{e(title)}</h1><div class="k2">{e(sub)}</div><div class="chips" style="margin-top:16px">{chips}</div>'
            f'<div class="hint">{e(hint)}</div></article></div>')


def _top_tags(cards: list[dict]) -> list[str]:
    cnt: dict[str, int] = {}
    for c in cards:
        for t in c["tags"]:
            cnt[t] = cnt.get(t, 0) + 1
    return [t for t, _ in sorted(cnt.items(), key=lambda kv: -kv[1])]


def week_range(monday: date) -> str:
    return f"{monday:%m.%d} ~ {monday + timedelta(days=6):%m.%d}"


def page(doc_title: str, week: str, monday: date, slides: list[str], weeks: list[tuple[str, date]], back: list[tuple[str, str]]) -> str:
    opts = "".join(f'<option value="{k}.html"{" selected" if k == week else ""}>{k} ({week_range(m)})</option>' for k, m in weeks)
    links = " · ".join(f'<a href="{e(u)}">{e(n)}</a>' for n, u in back)
    return f"""<!doctype html><html lang="ko"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover"><title>{e(doc_title)} · {e(week)}</title>
<style>{CARD_CSS}</style></head><body>
<div class="top"><div><b>{e(doc_title)}</b> · {e(week)} ({week_range(monday)})</div><div><select id="wk" aria-label="주차 선택">{opts}</select> · {links}</div></div>
<button class="nav l" id="prev" aria-label="이전 카드">‹</button><button class="nav r" id="next" aria-label="다음 카드">›</button>
<main class="deck" id="deck">{"".join(slides)}</main>
<div class="foot"><span id="cnt"></span><span class="dots" id="dots"></span></div>
<script>{CARD_JS}</script></body></html>"""


def app_slides(app: dict, week: str, monday: date, cards: list[dict], list_href: str, total_items: int, start: int = 1, grand: int | None = None) -> list[str]:
    accent = app.get("accent", "#2563eb")
    name = app["title"].replace("데일리", "").strip()
    grand = grand or len(cards)
    slides = [_cover(f"{week} · {week_range(monday)}", f"이번 주 {name} 핵심 {len(cards)}", f"한 주 동안 모인 {total_items}건 중에서 골랐어요",
                     _top_tags(cards), accent)]
    slides += [_news_card(start + i, grand, c, accent, list_href) for i, c in enumerate(cards)]
    return slides


def end_slide(title: str, links: list[tuple[str, str]], accent: str = "#0f766e") -> str:
    btns = "".join(f'<a class="btn{" p" if i == 0 else ""}" href="{e(u)}">{e(n)}</a>' for i, (n, u) in enumerate(links))
    return (f'<div class="slot"><article class="card end" style="--acc:{e(accent)}"><div class="no">끝</div>'
            f'<h2>{e(title)}</h2><div style="flex:1">{btns}</div>'
            f'<div class="src">모든 카드는 공개 출처의 제목·요약과 원문 링크입니다. 원문 내용과 저작권은 각 출처에 있습니다.</div></article></div>')
