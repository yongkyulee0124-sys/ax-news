"""PC에서 돌리는 '한국어 정리 + 카드 편집' 단계.

GitHub Actions 가 새벽에 수집한 결과(docs/<앱>/archive/*.json)를 받아, 한국어 정리가 없는 항목만 골라
모델(기본: PC에 로그인해 둔 Codex, SUMMARY_BACKEND=codex)로 정리하고, 날짜·주간·카드뉴스 페이지를 다시 만듭니다.
결과는 docs/<앱>/summary_cache.json, docs/weekly/edit_cache.json 에 저장돼, 이후 GitHub 수집도 그대로 씁니다.

사용 (저장소 루트에서):  python -m collector.enrich            최근 14일
                         python -m collector.enrich --days 7
보통은 pc/run-enrich.ps1 (Windows 예약 작업)이 부릅니다.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from . import archive, render, summarize, weekly

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
LOCAL = ROOT / "pc" / "cache"  # PC에만 남는 사본 (git 제외). push 충돌로 다시 받아도 이미 만든 정리를 다시 부르지 않게


def _merge_local(repo_file: Path, name: str) -> None:
    """저장소 캐시에 PC 사본을 합침 (저장소 쪽에 없는 항목만 더함)."""
    local = LOCAL / name
    if not local.exists():
        return
    repo = _load(repo_file, {})
    for k, v in _load(local, {}).items():
        repo.setdefault(k, v)
    repo_file.parent.mkdir(parents=True, exist_ok=True)
    _save(repo_file, repo)


def _keep_local(repo_file: Path, name: str) -> None:
    LOCAL.mkdir(parents=True, exist_ok=True)
    if repo_file.exists():
        (LOCAL / name).write_text(repo_file.read_text("utf-8"), "utf-8")
KST = timezone(timedelta(hours=9))


def _load(p: Path, default):
    try:
        return json.loads(p.read_text("utf-8"))
    except (OSError, ValueError):
        return default


def _save(p: Path, obj) -> None:
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=1), "utf-8")


def _card_candidates(days: list[dict]) -> list[dict]:
    """가장 최근 주의 카드 후보(넉넉히 30장)와 AX 깃허브 후보."""
    if not days:
        return []
    from datetime import date as _date
    latest = max(d["date"] for d in days)
    wk, _ = weekly.week_key(_date.fromisoformat(latest))
    same = [d for d in days if weekly.week_key(_date.fromisoformat(d["date"]))[0] == wk]
    data = weekly.merge_week(same)
    from . import cards
    picks = cards.pick_cards(data, limit=30)
    out = [c["item"] for c in picks] + [m for c in picks for m in c["related"][:1]]
    return out + [r["item"] for r in cards.ax_repos(data)]


def enrich_app(app_id: str, days: int) -> int:
    app_dir = DOCS / app_id
    arch = app_dir / "archive"
    since = (datetime.now(KST).date() - timedelta(days=days)).isoformat()
    files = sorted(f for f in arch.glob("????-??-??.json") if f.stem >= since)
    if not files:
        return 0
    cache_file = app_dir / "summary_cache.json"
    _merge_local(cache_file, f"{app_id}-summary.json")
    cache = _load(cache_file, {})
    before = len(cache)
    datas = [(f, _load(f, None)) for f in files]
    datas = [(f, d) for f, d in datas if d]
    # 이번 주 카드 후보 → 최신 날짜부터 그날의 핵심 → 나머지 순으로 (카드에 영어만 남지 않게)
    order = _card_candidates([d for _, d in datas])
    for _, d in sorted(datas, key=lambda x: x[1]["date"], reverse=True):
        by_id = {i["id"]: i for s in d["sections"] for i in s["items"]}
        order += [by_id[h] for h in d.get("highlights", []) if h in by_id]
        order += [i for s in d["sections"] for i in s["items"]]
    seen, todo = set(), []
    for it in order:
        if it["id"] not in seen:
            seen.add(it["id"])
            todo.append(it)
    summarize.summarize_items(todo, cache)
    _save(cache_file, dict(list(cache.items())[-6000:]))
    _keep_local(cache_file, f"{app_id}-summary.json")
    latest = _load(app_dir / "latest.json", None)
    for f, d in datas:
        summarize.apply_cache([i for s in d["sections"] for i in s["items"]], cache)
        if latest and d["date"] == latest.get("date") and not d.get("digest"):
            by_id = {i["id"]: i for s in d["sections"] for i in s["items"]}
            d["digest"] = summarize.digest(d["app"]["title"], [by_id[h] for h in d.get("highlights", []) if h in by_id])
        _save(f, d)
        if latest and d["date"] == latest.get("date"):
            _save(app_dir / "latest.json", d)
    archive.rebuild(app_dir)  # 날짜 페이지·오늘 페이지 다시 그림
    added = len(cache) - before
    print(f"[{app_id}] 새로 정리 {added}건 (저장된 정리 {len(cache)}건)")
    return added


def rebuild_hub() -> None:
    s = _load(DOCS / "summary.json", None)
    if not s:
        return
    for a in s.get("apps", []):
        d = _load(DOCS / a["id"] / "latest.json", None)
        if not d:
            continue
        by_id = {i["id"]: i for sec in d["sections"] for i in sec["items"]}
        a["digest"] = d.get("digest")
        a["highlights"] = [{k: by_id[h].get(k) for k in ("title", "link", "source", "tags", "ko_summary")} for h in d["highlights"] if h in by_id]
    _save(DOCS / "summary.json", s)
    (DOCS / "index.html").write_text(render.hub_page(s), "utf-8")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apps", nargs="*", default=["ai", "semi"])
    ap.add_argument("--days", type=int, default=14)
    a = ap.parse_args(argv)
    if not summarize.enabled():
        print("모델이 설정되지 않았어요. PC에서는 SUMMARY_BACKEND=codex 와 'codex login' 이 필요해요.")
        return 1
    print(f"모델: {summarize.backend()}")
    for app in a.apps:
        enrich_app(app, a.days)
    rebuild_hub()
    _merge_local(weekly.EDIT_CACHE, "edit.json")
    from . import reactions
    reactions.merge_local(LOCAL / "reactions.json")  # 반응 요약(Reddit 포함)은 PC에서만 만드니 사본을 합침
    weekly.main_args(a.apps)  # 주간 목록·카드뉴스 (카드 편집 포함) + 이번 주 한눈에 (반응·활용 포함)
    _keep_local(weekly.EDIT_CACHE, "edit.json")
    _keep_local(reactions.CACHE, "reactions.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
