"""주간 페이지 만들기: docs/<앱>/archive/YYYY-MM-DD.json 을 주(월~일) 단위로 묶어
docs/weekly/<앱>/ 에 주차별 HTML과 JSON, cards/ 에 카드뉴스, docs/weekly/brief/ 에 AI+반도체 월요일 브리핑을 만듭니다.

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

from . import cards as cardmod
from . import images
from .render import CSS, JS, _item, e, mi_chip

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
TOP_N = 12  # '이번 주 핵심'에 올릴 개수
EDIT_CACHE = DOCS / "weekly" / "edit_cache.json"  # 카드 편집(LLM) 결과 저장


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
<span class="arch"><select id="arch" aria-label="주차 선택">{opts}</select> · <a href="cards/{key}.html"><b>카드뉴스로 보기</b></a> · <a href="../../">데일리 홈</a></span></div></header>
<div class="toolbar"><input id="q" type="search" placeholder="이번 주 검색 (제목·요약·출처)">
<span class="chip" id="onlynew">처음 본 항목만</span>{mi_chip(data["sections"])}{nav}</div>
<div class="toolbar" style="position:static;border:0;padding-top:0">{tags}</div>
{"".join(secs) or '<div class="empty">이 주에는 모인 항목이 없어요.</div>'}
<details class="st"><summary>이 주에 합친 날짜</summary><p>{", ".join(data["dates"])}</p>
<p>모든 항목은 공개 출처의 제목·요약과 원문 링크입니다.</p></details>
</div><script>{JS}</script></body></html>"""


def pick_with_images(data: dict, fetch: bool) -> list[dict]:
    """카드를 고른 뒤 대표 이미지를 채움. 기사 페이지는 최신 주(fetch=True)에만 새로 열어 보고, 나머지는 저장된 결과만 씀."""
    cards = cardmod.pick_cards(data)
    targets = []
    for c in cards:
        if not c.get("image"):
            targets += [c["item"]] + c["related"][:2]
    cache = DOCS / "weekly" / "image_cache.json"
    if targets:
        if fetch:
            images.find_images(targets, cache)
        else:
            _apply_cache(targets, cache)
        for c in cards:
            if not c.get("image"):
                c["image"] = c["item"].get("image") or next((m.get("image") for m in c["related"] if m.get("image")), None)
    images.apply_links([c["item"] for c in cards])  # Google News 항목은 풀어 둔 원문 주소로 연결
    return cards


def ax_rows(data: dict, latest: bool) -> list[dict]:
    """AI 앱의 'AX 도구 깃허브' 코너 (모델은 최신 주에만 부름)."""
    rows = cardmod.ax_repos(data)
    if not rows:
        return []
    from . import summarize
    if latest or not summarize.enabled():
        return cardmod.enhance_ax(rows, EDIT_CACHE)
    import os
    os.environ["SUMMARY_BACKEND_OFF"] = "1"
    try:
        return cardmod.enhance_ax(rows, EDIT_CACHE)
    finally:
        os.environ.pop("SUMMARY_BACKEND_OFF", None)


def _apply_cache(items: list[dict], cache_file: Path) -> None:
    try:
        cache = json.loads(cache_file.read_text("utf-8")) if cache_file.exists() else {}
    except ValueError:
        return
    for it in items:
        if not it.get("image") and cache.get(it["id"]):
            it["image"] = cache[it["id"]]


def mi_parts(data: dict, latest: bool) -> tuple[list[dict], list[dict], dict]:
    from . import mi
    news, papers = mi.picks(data)
    images.apply_links(news + papers)
    return news, papers, cardmod.enhance_mi(news + papers, EDIT_CACHE, use_model=latest)


def mi_html(data: dict, latest: bool, accent: str) -> str:
    """반도체 덱의 '계측·검사 픽' 장 (모델은 최신 주에만 부름)."""
    news, papers, angles = mi_parts(data, latest)
    return cardmod.mi_slide(news, papers, angles, accent)


def feature_page(app_id: str, data: dict, k: str, m: date, cards: list[dict], weeks: list, latest: bool) -> None:
    """주간 하이라이트 (영상처럼 넘어가는 모션 페이지): 이번 주 이야기 하나. 대본은 최신 주에만 모델로 씀."""
    from . import feature
    semi = app_id == "semi"
    got = feature.script(cards, data["app"]["title"], EDIT_CACHE, cardmod.READER_SEMI if semi else cardmod.READER,
                         "계측·검사 관점" if semi else "우리 팀에게", use_model=latest)
    if not got:
        return
    pick, sc = got
    out = DOCS / "weekly" / "feature" / app_id
    out.mkdir(parents=True, exist_ok=True)
    links = [("이번 주 카드뉴스", f"../../{app_id}/cards/{k}.html"), ("월요일 브리핑", f"../../brief/{k}.html")]
    other = "ai" if semi else "semi"
    links.append(("AI·AX 하이라이트" if semi else "반도체 하이라이트", f"../{other}/{k}.html"))
    img = out / "img" / f"{k}-{pick['item']['id'][:8]}.jpg"  # 이야기가 바뀌면 새 그림
    if latest:
        feature.hero_image(sc, semi, img)  # PC에 agy 가 있을 때만 (없으면 그림 없이)
    html = feature.page(data["app"], k, cardmod.week_range(m), pick, sc, links, [w for w, _ in weeks], semi,
                        hero=f"img/{img.name}" if img.exists() else None)
    (out / f"{k}.html").write_text(html, "utf-8")
    (out / f"{k}.json").write_text(json.dumps({"week": k, "title": pick["item"]["title"], "link": pick["item"].get("orig") or pick["item"].get("link"),
                                               "sources": pick.get("sources"), **{x: sc.get(x) for x in ("kicker", "scenes")}},
                                              ensure_ascii=False, indent=1), "utf-8")
    if latest:
        (out / "index.html").write_text(html, "utf-8")


JUMPS = [("AI", "ai"), ("AX 깃허브", "ax"), ("반도체", "semi"), ("계측·검사 픽", "mi")]


def build(app_id: str) -> dict:
    """주간 페이지와 카드뉴스를 만들고 {주차: (월요일, 주간데이터)} 를 돌려줌 (월요일 브리핑용)."""
    days = load_days(app_id)
    if not days:
        print(f"[{app_id}] archive 없음 → 건너뜀")
        return {}
    groups: dict[str, list[dict]] = {}
    mondays: dict[str, date] = {}
    for d in days:
        k, m = week_key(date.fromisoformat(d["date"]))
        groups.setdefault(k, []).append(d)
        mondays[k] = m
    weeks = sorted(mondays.items(), key=lambda kv: kv[1], reverse=True)
    out = DOCS / "weekly" / app_id
    (out / "cards").mkdir(parents=True, exist_ok=True)
    result = {}
    for i, (k, m) in enumerate(weeks):
        data = merge_week(groups[k])
        result[k] = (m, data)
        html = page(data["app"], k, m, data, weeks)
        (out / f"{k}.html").write_text(html, "utf-8")
        (out / f"{k}.json").write_text(json.dumps({"week": k, "monday": m.isoformat(), **data}, ensure_ascii=False, indent=1), "utf-8")
        # 카드뉴스
        cards = pick_with_images(data, i == 0)
        ed = cardmod.enhance(cards, data["app"]["title"], EDIT_CACHE)  # 모델이 있거나 저장된 편집이 있을 때만
        ax = ax_rows(data, i == 0) if app_id == "ai" else []
        mh = mi_html(data, i == 0, data["app"].get("accent", "#2563eb")) if app_id == "semi" else ""
        total = sum(len(s["items"]) for s in data["sections"])
        slides = cardmod.app_slides(data["app"], k, m, cards, f"../{k}.html", data, flow=ed.get("flow"),
                                    for_team=ed.get("for_team"), ax=ax, mi_html=mh,
                                    team_label=ed.get("team_label") or "우리 팀이 해 볼 것")
        slides.append(cardmod.end_slide("이번 주 더 보기", [(f"이번 주 전체 {total}건 목록", f"../{k}.html"),
                                                         ("AI + 반도체 월요일 브리핑", f"../../brief/{k}.html"),
                                                         ("오늘 데일리", "../../../")], data["app"].get("accent", "#0f766e")))
        name = data["app"]["title"].replace("데일리", "카드뉴스")
        cpage = cardmod.page(name, k, m, slides, weeks, [("하이라이트 영상", f"../../feature/{app_id}/{k}.html"), ("목록", f"../{k}.html"), ("홈", "../../../")], JUMPS)
        (out / "cards" / f"{k}.html").write_text(cpage, "utf-8")
        (out / "cards" / f"{k}.json").write_text(json.dumps([{"title": c["item"]["title"], "link": c["item"].get("link"), "source": c["item"].get("source"),
                                                              "section": c["section"]["title"], "sources": c["sources"], "tags": c["tags"]} for c in cards],
                                                             ensure_ascii=False, indent=1), "utf-8")
        feature_page(app_id, data, k, m, cards, weeks, i == 0)
        if app_id == "semi":  # 모션 시안 (기존 카드는 그대로)
            from . import motion
            news, papers, angles = mi_parts(data, False)
            mpage = motion.page(data["app"], k, m, cards, data, weeks, ed.get("flow"), ed.get("for_team"),
                                ed.get("team_label") or "계측·검사 팀이 볼 것", news, papers, angles, f"../cards/{k}.html")
            (out / "motion").mkdir(exist_ok=True)
            (out / "motion" / f"{k}.html").write_text(mpage, "utf-8")
            if i == 0:
                (out / "motion" / "index.html").write_text(mpage, "utf-8")
        if i == 0:  # 가장 최근 주 = index.html
            (out / "index.html").write_text(html, "utf-8")
            (out / "cards" / "index.html").write_text(cpage, "utf-8")
    (out / "weeks.json").write_text(json.dumps([{"week": k, "monday": m.isoformat()} for k, m in weeks], ensure_ascii=False, indent=1), "utf-8")
    print(f"[{app_id}] {len(weeks)}주 → {out.relative_to(ROOT)} (카드뉴스 포함)")
    return result


def build_brief(per_app: dict[str, dict]) -> None:
    """월요일 브리핑: 앱별 카드를 한 덱으로 (표지 → AI 카드 → 반도체 카드 → 끝)."""
    keys = sorted({k for r in per_app.values() for k in r}, reverse=True)
    if not keys:
        return
    out = DOCS / "weekly" / "brief"
    out.mkdir(parents=True, exist_ok=True)
    weeks = [(k, next(r[k][0] for r in per_app.values() if k in r)) for k in keys]
    for i, (k, m) in enumerate(weeks):
        decks = []
        for app_id, r in per_app.items():
            if k in r:
                data = r[k][1]
                decks.append((app_id, data, pick_with_images(data, False)))
        grand = sum(len(c) for _, _, c in decks)
        tags = []
        for _, _, cs in decks:
            tags += [t for t in cardmod._top_tags(cs) if t not in tags]
        slides = [cardmod._cover(f"{k} · {cardmod.week_range(m)}", "월요일 브리핑",
                                 " · ".join(f'{d["app"]["title"].replace("데일리", "").strip()} {len(cs)}장' for _, d, cs in decks), tags, "#0f766e")]
        n = 1
        for app_id, data, cs in decks:
            total = sum(len(s["items"]) for s in data["sections"])
            ed = cardmod.enhance(cs, data["app"]["title"], EDIT_CACHE)
            ax = ax_rows(data, i == 0) if app_id == "ai" else []
            mh = mi_html(data, i == 0, data["app"].get("accent", "#2563eb")) if app_id == "semi" else ""
            slides += cardmod.app_slides(data["app"], k, m, cs, f"../{app_id}/{k}.html", data, start=n, grand=grand,
                                         flow=ed.get("flow"), for_team=ed.get("for_team"), ax=ax, mi_html=mh,
                                         team_label=ed.get("team_label") or "우리 팀이 해 볼 것")
            n += len(cs)
        slides.append(cardmod.end_slide("이번 주 브리핑 끝", [(f'{d["app"]["title"].replace("데일리", "위클리")} 전체 목록', f"../{a}/{k}.html") for a, d, _ in decks]
                                        + [("오늘 데일리", "../../")]))
        html = cardmod.page("월요일 브리핑", k, m, slides, weeks, [("이번 주 한눈에", f"../{k}.html"), ("AI 하이라이트", f"../feature/ai/{k}.html"),
                                                                  ("반도체 하이라이트", f"../feature/semi/{k}.html"), ("홈", "../../")], JUMPS)
        (out / f"{k}.html").write_text(html, "utf-8")
        if i == 0:
            (out / "index.html").write_text(html, "utf-8")
    print(f"[brief] {len(weeks)}주 → {out.relative_to(ROOT)}")


def main_args(apps: list[str]) -> None:
    per_app = {a: build(a) for a in apps}
    build_brief({a: r for a, r in per_app.items() if r})
    from . import landing  # 이번 주 한눈에 (사내 링크용 첫 화면): docs/weekly/index.html
    try:
        landing.build({a: r for a, r in per_app.items() if r})
    except Exception as ex:  # noqa: BLE001  첫 화면이 실패해도 나머지 주간 결과는 그대로 둠
        print(f"[이번 주 한눈에] 실패: {ex}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apps", nargs="*", default=["ai", "semi"])
    main_args(ap.parse_args().apps)


if __name__ == "__main__":
    main()
