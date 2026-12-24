"""정적 HTML 렌더링 (외부 CDN·폰트 없음 → 내부망 iframe에서도 그대로 동작)."""
from __future__ import annotations

import html
from datetime import datetime, timedelta, timezone

KST = timezone(timedelta(hours=9))
KIND_LABEL = {"news": "뉴스", "paper": "논문", "patent": "특허", "repo": "저장소", "discussion": "토론", "video": "영상"}


def e(s) -> str:
    return html.escape(str(s or ""), quote=True)


def safe_url(u: str | None) -> str:
    return e(u) if u and u.startswith(("https://", "http://")) else "#"


def fmt_date(iso: str | None) -> str:
    if not iso:
        return ""
    try:
        d = datetime.fromisoformat(iso).astimezone(KST)
    except ValueError:
        return ""
    return d.strftime("%m/%d") if (d.hour, d.minute) == (9, 0) else d.strftime("%m/%d %H:%M")


CSS = """
:root{--bg:#f7f8fa;--card:#fff;--fg:#14161a;--muted:#5d6470;--line:#e4e7ec;--chip:#eef1f5;--new:#e11d48;--acc:ACCENT}
@media (prefers-color-scheme:dark){:root{--bg:#0f1115;--card:#171a20;--fg:#e8eaee;--muted:#9aa3b0;--line:#272c35;--chip:#222730}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:15px/1.55 -apple-system,BlinkMacSystemFont,"Segoe UI","Malgun Gothic","Apple SD Gothic Neo",sans-serif}
a{color:inherit}.wrap{max-width:1100px;margin:0 auto;padding:20px 16px 48px}
header.top{display:flex;flex-wrap:wrap;gap:8px 16px;align-items:flex-end;justify-content:space-between;border-bottom:3px solid var(--acc);padding-bottom:12px;margin-bottom:16px}
h1{margin:0;font-size:24px}.sub{color:var(--muted);font-size:13px}.meta{color:var(--muted);font-size:13px;text-align:right}
.meta b{color:var(--fg)}select,input[type=search]{font:inherit;padding:6px 10px;border:1px solid var(--line);border-radius:8px;background:var(--card);color:var(--fg)}
.digest{background:var(--card);border-left:4px solid var(--acc);border-radius:8px;padding:12px 16px;margin-bottom:16px;white-space:pre-line}
.toolbar{position:sticky;top:0;z-index:5;background:var(--bg);padding:8px 0;display:flex;flex-wrap:wrap;gap:6px;align-items:center;border-bottom:1px solid var(--line);margin-bottom:12px}
.chip{border:1px solid var(--line);background:var(--card);border-radius:999px;padding:3px 10px;font-size:13px;cursor:pointer;color:var(--fg);text-decoration:none;white-space:nowrap}
.chip.on{background:var(--acc);border-color:var(--acc);color:#fff}.chip .n{color:var(--muted);margin-left:4px}.chip.on .n{color:#fff}
.toolbar input[type=search]{flex:1;min-width:160px}
h2{font-size:17px;margin:26px 0 10px;display:flex;align-items:center;gap:8px}h2 .n{color:var(--muted);font-weight:400;font-size:13px}
.hl{display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:10px}
.hl .it{border-top:3px solid var(--acc)}
.list{display:flex;flex-direction:column;gap:8px}
.it{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:10px 14px}
.it .t{font-weight:600;text-decoration:none}.it .t:hover{text-decoration:underline}
.it .m{font-size:12.5px;color:var(--muted);margin-top:3px;display:flex;flex-wrap:wrap;gap:4px 8px;align-items:center}
.it .s{font-size:13.5px;color:var(--muted);margin-top:5px;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;cursor:pointer}
.it .s.open{-webkit-line-clamp:unset}.it .ko{font-size:13.5px;margin-top:5px}
.chip.mi{border-color:var(--acc);font-weight:700}.tag.mi{background:var(--acc);color:#fff}
.tag{background:var(--chip);border-radius:5px;padding:0 6px;font-size:12px;color:var(--fg)}
.badge{background:var(--new);color:#fff;border-radius:5px;padding:0 6px;font-size:11px;font-weight:700}
.kind{border:1px solid var(--line);border-radius:5px;padding:0 5px;font-size:11.5px}
.empty{color:var(--muted);font-size:13px;padding:6px 2px}
details.st{margin-top:32px;font-size:13px;color:var(--muted)}details.st table{border-collapse:collapse;width:100%;margin-top:8px}
details.st td,details.st th{border-bottom:1px solid var(--line);padding:4px 6px;text-align:left;vertical-align:top}
.ok{color:#16a34a}.error{color:var(--new)}.skip{color:#d97706}
.hidden{display:none!important}
body.embed .wrap{padding-top:8px}body.embed header.top .sub,body.embed details.st,body.embed .arch{display:none}
"""

JS = """
(function(){
  var q=new URLSearchParams(location.search);if(q.get('embed')==='1')document.body.classList.add('embed');
  var box=document.getElementById('q'),onlyNew=document.getElementById('onlynew'),activeTag=null;
  function apply(){
    var term=(box.value||'').toLowerCase(),nn=onlyNew.classList.contains('on');
    document.querySelectorAll('section.sec').forEach(function(sec){
      var shown=0;
      sec.querySelectorAll('.it').forEach(function(it){
        var ok=(!term||it.dataset.text.indexOf(term)>=0)&&(!nn||it.dataset.new==='1')&&(!activeTag||(it.dataset.tags||'').split('|').indexOf(activeTag)>=0);
        it.classList.toggle('hidden',!ok);if(ok)shown++;
      });
      sec.classList.toggle('hidden',shown===0&&(term||nn||activeTag));
    });
  }
  box.addEventListener('input',apply);
  onlyNew.addEventListener('click',function(){onlyNew.classList.toggle('on');apply();});
  document.querySelectorAll('[data-tag]').forEach(function(c){c.addEventListener('click',function(){
    var t=c.dataset.tag;activeTag=(activeTag===t)?null:t;
    document.querySelectorAll('[data-tag]').forEach(function(x){x.classList.toggle('on',x.dataset.tag===activeTag);});apply();});});
  document.querySelectorAll('.it .s').forEach(function(s){s.addEventListener('click',function(){s.classList.toggle('open');});});
  var sel=document.getElementById('arch');if(sel)sel.addEventListener('change',function(){if(sel.value)location.href=sel.value;});
})();
"""


def mi_chip(sections: list[dict]) -> str:
    """'계측·검사' 탭: 누르면 계측·검사 관련 기사·논문만 보임 (해당 항목이 있을 때만)."""
    from . import mi
    n = len({i["id"] for s in sections for i in s["items"] if mi.is_mi(i)})
    return (f'<span class="chip mi" data-tag="{mi.LABEL}" title="계측·검사 관련 기사·논문만 보기">{mi.LABEL} 탭<span class="n">{n}</span></span>'
            if n else "")


def _item(it: dict) -> str:
    x = it.get("extra") or {}
    meta = [f'<span class="kind">{e(KIND_LABEL.get(it["kind"], it["kind"]))}</span>', e(it.get("source"))]
    d = fmt_date(it.get("published"))
    if d:
        meta.append(e(d))
    if it.get("new"):
        meta.insert(0, '<span class="badge">NEW</span>')
    if x.get("authors"):
        meta.append(e(x["authors"]))
    if x.get("upvotes"):
        meta.append(f"▲ {e(x['upvotes'])}")
    if x.get("points"):
        meta.append(f'▲ {e(x["points"])} · <a href="{safe_url(x.get("discussion"))}" target="_blank" rel="noopener">댓글 {e(x.get("comments") or 0)}</a>')
    if x.get("views"):
        meta.append(f"조회 {int(x['views']):,}")
    if x.get("via"):
        meta.append(f'<a href="{safe_url(x.get("discussion"))}" target="_blank" rel="noopener">소개글: {e(str(x["via"])[:40])}</a>')
    if x.get("stars"):
        meta.append(f"★ {e(x['stars'])}" + (f" · {e(x['language'])}" if x.get("language") else ""))
    if x.get("number"):
        meta.append(e(x["number"]))
    if x.get("applicants"):
        meta.append(e(x["applicants"]))
    from . import mi
    tags = list(it.get("tags", []))
    if mi.is_mi(it):
        meta.insert(1, f'<span class="tag mi">{mi.LABEL}</span>')
        tags.append(mi.LABEL)
    meta += [f'<span class="tag">{e(t)}</span>' for t in it.get("tags", [])]
    ko = f'<div class="ko">{e(it["ko_summary"])}</div>' if it.get("ko_summary") else ""
    summ = f'<div class="s" title="눌러서 펼치기">{e(it["summary"])}</div>' if it.get("summary") else ""
    text = e((it["title"] + " " + it.get("summary", "") + " " + (it.get("source") or "")).lower())
    return (f'<article class="it" data-new="{1 if it.get("new") else 0}" data-tags="{e("|".join(tags))}" data-text="{text}">'
            f'<a class="t" href="{safe_url(it.get("link"))}" target="_blank" rel="noopener">{e(it["title"])}</a>'
            f'<div class="m">{" · ".join(meta)}</div>{ko}{summ}</article>')


def _day_nav(today: str, dates: list[str], base: str) -> str:
    """이전·다음 날 링크 (dates 는 최신순)."""
    if today not in dates:
        return ""
    i = dates.index(today)
    older = dates[i + 1] if i + 1 < len(dates) else None
    newer = dates[i - 1] if i > 0 else None
    parts = []
    if older:
        parts.append(f'<a href="{base}archive/{older}.html">← {older[5:]}</a>')
    if newer:
        parts.append(f'<a href="{base}archive/{newer}.html">{newer[5:]} →</a>')
    return f'<br><span class="arch">{" · ".join(parts)}</span>' if parts else ""


def archive_index(app: dict, rows: list[dict]) -> str:
    """지난 날짜 모아보기: 날짜마다 건수와 그날의 핵심 3개, 주 단위로 묶어 카드뉴스·주간 목록 링크."""
    weekday = "월화수목금토일"
    blocks, cur_week = [], None
    for r in rows:
        if r["week"] != cur_week:
            cur_week = r["week"]
            blocks.append(f'<h2 class="wk">{e(r["week"])} <span class="n"><a href="../../weekly/{e(app["id"])}/cards/{e(r["week"])}.html">카드뉴스</a>'
                          f' · <a href="../../weekly/{e(app["id"])}/{e(r["week"])}.html">주간 목록</a></span></h2>')
        hl = "".join(f'<li><a href="{safe_url(h.get("link"))}" target="_blank" rel="noopener">{e(h["title"])}</a>'
                     f' <span class="sub">{e(h.get("source"))}</span></li>' for h in r["highlights"][:3])
        blocks.append(f'<div class="it"><a class="t" href="{e(r["date"])}.html">{e(r["date"])} ({weekday[r["wd"]]}) →</a>'
                      f'<div class="m">새 항목 {r["new"]} / 전체 {r["total"]}</div>'
                      + (f'<ul style="padding-left:18px;margin:6px 0 0">{hl}</ul>' if hl else "") + '</div>')
    css = CSS.replace("ACCENT", app.get("accent", "#2563eb")) + ".wk{font-size:16px;margin:22px 0 8px}.wk .n{font-weight:400;font-size:13px}"
    return f"""<!doctype html><html lang="ko"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{e(app["title"])} · 지난 날짜</title>
<style>{css}</style></head><body><div class="wrap">
<header class="top"><div><h1>{e(app["title"])} · 지난 날짜</h1><div class="sub">모은 날 {len(rows)}일 · 날짜를 누르면 그날 전체 목록</div></div>
<div class="meta"><a href="../">오늘</a> · <a href="../../">홈</a></div></header>
{"".join(blocks) or '<div class="empty">아직 기록이 없어요.</div>'}
</div></body></html>"""


def app_page(data: dict, dates: list[str], archive: bool = False) -> str:
    app = data["app"]
    base = "../" if archive else ""
    by_id = {i["id"]: i for s in data["sections"] for i in s["items"]}
    hl = [by_id[h] for h in data["highlights"] if h in by_id]
    tag_count: dict[str, int] = {}
    for s in data["sections"]:
        for i in s["items"]:
            for t in i.get("tags", []):
                tag_count[t] = tag_count.get(t, 0) + 1
    tag_chips = "".join(f'<span class="chip" data-tag="{e(t)}">{e(t)}<span class="n">{n}</span></span>'
                        for t, n in sorted(tag_count.items(), key=lambda kv: -kv[1]))
    nav = "".join(f'<a class="chip" href="#{e(s["id"])}">{e(s["title"])}<span class="n">{len(s["items"])}</span></a>'
                  for s in data["sections"])
    opts = "".join(f'<option value="{base}archive/{d}.html"{" selected" if d == data["date"] else ""}>{d}</option>'
                   for d in dates[:60])
    secs = []
    if hl:
        secs.append(f'<section class="sec" id="highlights"><h2>오늘의 핵심 <span class="n">새 항목 중 관심 태그 순</span></h2>'
                    f'<div class="hl">{"".join(_item(i) for i in hl)}</div></section>')
    for s in data["sections"]:
        body = "".join(_item(i) for i in s["items"]) or '<div class="empty">오늘은 새 항목이 없어요.</div>'
        secs.append(f'<section class="sec" id="{e(s["id"])}"><h2>{e(s["title"])} <span class="n">{len(s["items"])}건</span></h2>'
                    f'<div class="list">{body}</div></section>')
    rows = "".join(f'<tr><td>{e(r["section"])}</td><td>{e(r["source"])}</td><td class="{e(r["state"])}">{e(r["state"])}</td>'
                   f'<td>{e(r["note"])}</td></tr>' for r in data["status"])
    errs = sum(1 for r in data["status"] if r["state"] == "error")
    digest = f'<div class="digest">{e(data["digest"])}</div>' if data.get("digest") else ""
    title = f'{app["title"]} · {data["date"]}'
    return f"""<!doctype html><html lang="ko"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{e(title)}</title>
<style>{CSS.replace("ACCENT", app.get("accent", "#2563eb"))}</style></head><body><div class="wrap">
<header class="top"><div><h1>{e(app["title"])}</h1><div class="sub">{e(app.get("subtitle"))}</div></div>
<div class="meta"><b>{e(data["date"])}</b> · 새 항목 <b>{data["counts"]["new"]}</b> / 전체 {data["counts"]["total"]}<br>
갱신 {e(data["generated_at"].replace("T", " "))} KST <span class="arch">· <select id="arch" aria-label="날짜 선택">{opts}</select>
· <a href="{base}archive/">지난 날짜 모아보기</a> · <a href="{base}../weekly/{e(app["id"])}/cards/">이번 주 카드뉴스</a> · <a href="{base}../">홈</a></span>
{_day_nav(data["date"], dates, base)}</div></header>
{digest}
<div class="toolbar"><input id="q" type="search" placeholder="검색 (제목·요약·출처)">
<span class="chip" id="onlynew">새 항목만</span>{mi_chip(data["sections"])}{nav}</div>
<div class="toolbar" style="position:static;border:0;padding-top:0">{tag_chips}</div>
{"".join(secs)}
<details class="st"><summary>출처 상태 ({len(data["status"])}개 중 실패 {errs}개)</summary>
<table><tr><th>섹션</th><th>출처</th><th>상태</th><th>내용</th></tr>{rows}</table>
<p>모든 항목은 공개 출처의 제목·요약과 원문 링크입니다. 원문 내용과 저작권은 각 출처에 있습니다.</p></details>
</div><script>{JS}</script></body></html>"""


def hub_page(summary: dict) -> str:
    cards = []
    for a in summary["apps"]:
        hl = "".join(f'<li><a href="{safe_url(h["link"])}" target="_blank" rel="noopener">{e(h["title"])}</a>'
                     f' <span class="sub">{e(h["source"])}</span></li>' for h in a["highlights"][:5])
        cards.append(f'<div class="it"><a class="t" href="{e(a["url"])}" style="font-size:19px">{e(a["title"])} →</a>'
                     f'<div class="m">{e(a["date"])} · 새 항목 {a["counts"]["new"]} / 전체 {a["counts"]["total"]}</div>'
                     + (f'<div class="digest" style="margin:8px 0">{e(a["digest"])}</div>' if a.get("digest") else "")
                     + f'<ul style="padding-left:18px;margin:8px 0 0">{hl or "<li class=sub>오늘 핵심 항목 없음</li>"}</ul>'
                     + f'<div class="m" style="margin-top:8px"><a href="weekly/{e(a["id"])}/cards/">이번 주 카드뉴스</a> · <a href="weekly/{e(a["id"])}/">주간 목록</a>'
                     + f' · <a href="{e(a["id"])}/archive/">지난 날짜</a></div></div>')
    return f"""<!doctype html><html lang="ko"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>AX 데일리</title>
<style>{CSS.replace("ACCENT", "#0f766e")}</style></head><body><div class="wrap">
<header class="top"><div><h1>AX 데일리</h1><div class="sub">매일 아침 자동 갱신되는 AI·반도체 동향</div></div>
<div class="meta">갱신 {e(summary["generated_at"].replace("T", " "))} KST</div></header>
<a class="it" href="weekly/" style="display:block;text-decoration:none;margin-bottom:10px;border-left:6px solid #22d3ee">
<b style="font-size:18px">이번 주 한눈에 · AI·AX / 반도체 →</b><div class="m">분야를 골라 이번 주 하이라이트, 핵심 10개, AX 깃허브나 계측·검사 픽, 나머지 목록까지 한 페이지에서 봐요.</div></a>
<a class="it" href="weekly/brief/" style="display:block;text-decoration:none;margin-bottom:14px;border-left:6px solid #0f766e">
<b style="font-size:18px">월요일 브리핑 · 이번 주 핵심 카드뉴스 →</b><div class="m">AI와 반도체 이번 주 핵심을 한 장씩 넘겨 보고, 궁금한 카드는 원문이나 주간 목록으로 들어가요.</div></a>
<div class="hl" style="grid-template-columns:repeat(auto-fill,minmax(320px,1fr))">{"".join(cards)}</div>
<details class="st"><summary>대시보드 연동용 주소</summary><ul>
<li>요약 JSON: <code>summary.json</code></li><li>앱별 전체 JSON: <code>ai/latest.json</code>, <code>semi/latest.json</code></li>
<li>iframe용: <code>ai/?embed=1</code>, <code>semi/?embed=1</code></li><li>날짜별 기록: <code>ai/archive/index.json</code></li>
<li>이번 주 한눈에: <code>weekly/</code> (분야 고르기), <code>weekly/home/ai/</code>, <code>weekly/home/semi/</code> (데이터 <code>latest.json</code>, iframe은 <code>?embed=1</code>)</li>
<li>주간 묶음: <code>weekly/ai/</code>, <code>weekly/semi/</code> (주차 목록 <code>weekly/ai/weeks.json</code>)</li>
<li>카드뉴스: <code>weekly/brief/</code> (AI+반도체), <code>weekly/ai/cards/</code>, <code>weekly/semi/cards/</code>, iframe은 <code>?embed=1</code></li></ul></details>
</div><script>if(new URLSearchParams(location.search).get('embed')==='1')document.body.classList.add('embed');</script></body></html>"""
