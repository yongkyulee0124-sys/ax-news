"""주간 페이지 만들기: docs/<앱>/archive/YYYY-MM-DD.json 을 주(월~일) 단위로 묶어
docs/weekly/<앱>/ 에 주차별 HTML과 JSON을 만듭니다.

사용:  python -m collector.weekly              # ai, semi 모두
       python -m collector.weekly --apps ai

- 외부 패키지 없음(표준 라이브러리만). 화면 스타일은 collector/render.py 를 그대로 씁니다.
- 매주 월요일 아침에 보려면 daily 워크플로가 끝난 뒤 이 명령을 한 번 더 돌리면 됩니다(README 참고).
"""
from __future__ import annotations

import argparse
import json
from datetime import date, timedelta
from pathlib import Path

from .render import CSS, JS, _item, e

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
TOP_N = 12  # '이번 주 핵심'에 올릴 개수


def week_key(d: date) -> tuple[str, date]:
    """ISO 주차 키(예: 2026-W51)와 그 주 월요일."""
    y, w, _ = d.isocalendar()
    return f"{y}-W{w:02d}", d - timedelta(days=d.weekday())


def load_days(app: str) -> list[dict]:
    days = []
    for p in sorted((DOCS / app / "archive").glob("????-??-??.json")):
        try:
            days.append(json.loads(p.read_text("utf-8")))
        except (OSError, ValueError):
            continue
    return days


def merge_week(days: list[dict]) -> dict:
    """한 주의 일별 데이터를 섹션별로 합치고 같은 항목(id)은 한 번만 남김."""
    first = days[-1]
    sections: dict[str, dict] = {}
    seen: set[str] = set()
    hl_ids: list[str] = []
    for d in sorted(days, key=lambda x: x["date"]):
        hl_ids += [h for h in d.get("highlights", []) if h not in hl_ids]
        for s in d["sections"]:
            sec = sections.setdefault(s["id"], {"id": s["id"], "title": s["title"], "items": []})
            for it in s["items"]:
                if it["id"] in seen:
                    continue
                seen.add(it["id"])
                sec["items"].append(it)
    for sec in sections.values():  # 관심 태그 점수 높은 순, 같으면 최신 순
        sec["items"].sort(key=lambda i: i.get("published") or "", reverse=True)
        sec["items"].sort(key=lambda i: -(i.get("focus") or 0))
    by_id = {i["id"]: i for s in sections.values() for i in s["items"]}
    pool = [by_id[h] for h in hl_ids if h in by_id]
    pool.sort(key=lambda i: -(i.get("focus") or 0))
    return {"app": first["app"], "sections": list(sections.values()), "highlights": [i["id"] for i in pool[:TOP_N]],
            "dates": sorted(d["date"] for d in days)}


def page(app: dict, key: str, monday: date, data: dict, weeks: list[tuple[str, date]]) -> str:
    by_id = {i["id"]: i for s in data["sections"] for i in s["items"]}
    hl = [by_id[h] for h in data["highlights"] if h in by_id]
    total = sum(len(s["items"]) for s in data["sections"])
    tag_count: dict[str, int] = {}
    for s in data["sections"]:
        for i in s["items"]:
            for t in i.get("tags", []):
                tag_count[t] = tag_count.get(t, 0) + 1
    tags = "".join(f'<span class="chip" data-tag="{e(t)}">{e(t)}<span class="n">{n}</span></span>'
                   for t, n in sorted(tag_count.items(), key=lambda kv: -kv[1])[:20])
    nav = "".join(f'<a class="chip" href="#{e(s["id"])}">{e(s["title"])}<span class="n">{len(s["items"])}</span></a>'
                  for s in data["sections"] if s["items"])
    opts = "".join(f'<option value="{k}.html"{" selected" if k == key else ""}>{k} ({m:%m/%d}~{m + timedelta(days=6):%m/%d})</option>'
                   for k, m in weeks)
    secs = []
    if hl:
        secs.append(f'<section class="sec" id="highlights"><h2>이번 주 핵심 <span class="n">관심 태그 순 {len(hl)}건</span></h2>'
                    f'<div class="hl">{"".join(_item(i) for i in hl)}</div></section>')
    for s in data["sections"]:
        if not s["items"]:
            continue
        secs.append(f'<section class="sec" id="{e(s["id"])}"><h2>{e(s["title"])} <span class="n">{len(s["items"])}건</span></h2>'
                    f'<div class="list">{"".join(_item(i) for i in s["items"])}</div></section>')
    rng = f"{monday:%Y.%m.%d} ~ {monday + timedelta(days=6):%m.%d}"
    return f"""<!doctype html><html lang="ko"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{e(app["title"].replace("데일리", "위클리"))} · {key}</title>
<style>{CSS.replace("ACCENT", app.get("accent", "#2563eb"))}</style></head><body><div class="wrap">
<header class="top"><div><h1>{e(app["title"].replace("데일리", "위클리"))}</h1><div class="sub">{e(app.get("subtitle"))} · 한 주 묶음</div></div>
<div class="meta"><b>{key}</b> ({rng}) · <b>{total}</b>건 · 수집일 {len(data["dates"])}일<br>
<span class="arch"><select id="arch" aria-label="주차 선택">{opts}</select> · <a href="../../">데일리 홈</a></span></div></header>
<div class="toolbar"><input id="q" type="search" placeholder="이번 주 검색 (제목·요약·출처)">
<span class="chip" id="onlynew">처음 본 항목만</span>{nav}</div>
<div class="toolbar" style="position:static;border:0;padding-top:0">{tags}</div>
{"".join(secs) or '<div class="empty">이 주에는 모인 항목이 없어요.</div>'}
<details class="st"><summary>이 주에 합친 날짜</summary><p>{", ".join(data["dates"])}</p>
<p>모든 항목은 공개 출처의 제목·요약과 원문 링크입니다.</p></details>
</div><script>{JS}</script></body></html>"""


def build(app_id: str) -> list[str]:
    days = load_days(app_id)
    if not days:
        print(f"[{app_id}] archive 없음 → 건너뜀")
        return []
    groups: dict[str, list[dict]] = {}
    mondays: dict[str, date] = {}
    for d in days:
        k, m = week_key(date.fromisoformat(d["date"]))
        groups.setdefault(k, []).append(d)
        mondays[k] = m
    weeks = sorted(mondays.items(), key=lambda kv: kv[1], reverse=True)
    out = DOCS / "weekly" / app_id
    out.mkdir(parents=True, exist_ok=True)
    for i, (k, m) in enumerate(weeks):
        data = merge_week(groups[k])
        html = page(data["app"], k, m, data, weeks)
        (out / f"{k}.html").write_text(html, "utf-8")
        (out / f"{k}.json").write_text(json.dumps({"week": k, "monday": m.isoformat(), **data}, ensure_ascii=False, indent=1), "utf-8")
        if i == 0:  # 가장 최근 주 = index.html
            (out / "index.html").write_text(html, "utf-8")
    (out / "weeks.json").write_text(json.dumps([{"week": k, "monday": m.isoformat()} for k, m in weeks], ensure_ascii=False, indent=1), "utf-8")
    print(f"[{app_id}] {len(weeks)}주 → {out.relative_to(ROOT)}")
    return [k for k, _ in weeks]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apps", nargs="*", default=["ai", "semi"])
    for a in ap.parse_args().apps:
        build(a)


if __name__ == "__main__":
    main()
