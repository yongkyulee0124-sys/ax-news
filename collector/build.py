"""수집 → 필터·태그 → JSON 저장 → HTML 렌더링.

사용:  python -m collector.build              # 두 앱 모두
       python -m collector.build --apps semi  # 하나만
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
import tomllib
from datetime import datetime, timedelta, timezone
from pathlib import Path

from . import archive, render, summarize
from .sources import REGISTRY, SkipSource

ROOT = Path(__file__).resolve().parent.parent
KST = timezone(timedelta(hours=9))


def _norm_title(t: str) -> str:
    return re.sub(r"[^0-9a-z가-힣]+", "", t.lower())[:80]


def load_json(p: Path, default):
    try:
        return json.loads(p.read_text("utf-8"))
    except (OSError, ValueError):
        return default


def write_json(p: Path, data):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, ensure_ascii=False, indent=1), "utf-8")


def build_app(cfg_path: Path, out_root: Path, now: datetime) -> dict:
    cfg = tomllib.loads(cfg_path.read_text("utf-8"))
    app = cfg["app"]
    app_dir = out_root / app["id"]
    today = now.astimezone(KST).strftime("%Y-%m-%d")
    print(f"\n=== {app['title']} ({today}) ===")

    excl = re.compile(app["exclude"], re.I) if app.get("exclude") else None
    tags = [(t["name"], re.compile(t["pattern"], re.I), bool(t.get("focus"))) for t in cfg.get("tag", [])]
    seen = load_json(app_dir / "seen.json", {})
    ctx = {"now": now}
    status, sections, used_ids, used_titles = [], [], set(), set()

    for sec in cfg["section"]:
        horizon = now - timedelta(days=sec.get("lookback_days", 3))
        pool = []
        for src in sec.get("source", []):
            label = src.get("name") or f"{src['type']}: {src.get('query', '')[:40]}"
            t0 = time.time()
            try:
                got = REGISTRY[src["type"]](src, ctx)
                state, note = "ok", f"{len(got)}건"
            except SkipSource as e:
                got, state, note = [], "skip", str(e)
            except Exception as e:  # noqa: BLE001  출처 하나가 실패해도 계속
                got, state, note = [], "error", str(e)[:200]
            if src.get("must_match"):
                rx = re.compile(src["must_match"], re.I)
                title_only = src.get("match_title_only")
                got = [g for g in got if rx.search(g["title"] if title_only else g["title"] + " " + g["summary"])]
            if excl:
                got = [g for g in got if not excl.search(g["title"] + " " + g["summary"])]
            print(f"  [{state}] {sec['title']} / {label} → {note} ({time.time() - t0:.1f}s)")
            status.append({"section": sec["title"], "source": label, "type": src["type"],
                           "state": state, "note": note, "kept": len(got)})
            pool.extend(got)

        items = []
        for it in pool:
            pub = datetime.fromisoformat(it["published"]) if it.get("published") else None
            if pub and pub < horizon:
                continue
            nt = _norm_title(it["title"])
            if it["id"] in used_ids or nt in used_titles:
                continue
            used_ids.add(it["id"])
            used_titles.add(nt)
            text = it["title"] + " " + it["summary"]
            it["tags"] = [n for n, rx, _ in tags if rx.search(text)]
            it["focus"] = sum(1 for n, rx, f in tags if f and rx.search(text))
            first = seen.get(it["id"])
            if not first:
                seen[it["id"]] = first = today
            it["first_seen"] = first
            it["new"] = first == today
            items.append(it)

        key = sec.get("sort", "date")
        if key == "date":
            items.sort(key=lambda x: (x.get("published") or ""), reverse=True)
        else:
            items.sort(key=lambda x: (x.get("extra") or {}).get(key) or 0, reverse=True)
        sections.append({"id": sec["id"], "title": sec["title"], "items": items[: sec.get("max_items", 30)]})

    # 오늘의 핵심: 새로 들어왔고 관심 태그가 맞는 항목
    pool = [i for s in sections for i in s["items"] if i["new"] and i["focus"]]
    pool.sort(key=lambda x: (x["focus"], x.get("published") or ""), reverse=True)
    # 섹션별 최대 3개로 고르게
    per, highlights = {}, []
    sec_of = {i["id"]: s["id"] for s in sections for i in s["items"]}
    for it in pool:
        k = sec_of[it["id"]]
        if per.get(k, 0) < 3:
            per[k] = per.get(k, 0) + 1
            highlights.append(it)
        if len(highlights) == 8:
            break

    digest = None
    # PC(Codex)나 키로 만든 한국어 정리가 저장돼 있으면 모델 없이도 붙임 → GitHub 수집이 정리를 지우지 않음
    summarize.apply_cache([i for s in sections for i in s["items"]], load_json(app_dir / "summary_cache.json", {}))
    prev = load_json(app_dir / "archive" / f"{today}.json", {})
    if prev.get("digest"):
        digest = prev["digest"]
    if summarize.enabled():
        cache = load_json(app_dir / "summary_cache.json", {})
        # 오늘의 핵심을 먼저, 그다음 새 항목 전부 (카드뉴스·주간 목록도 한국어로 보이게)
        rest = [i for s in sections for i in s["items"] if i not in highlights]
        everything = highlights + [i for i in rest if i["new"]] + [i for i in rest if not i["new"]]
        summarize.summarize_items(everything, cache)
        digest = summarize.digest(app["title"], highlights)
        write_json(app_dir / "summary_cache.json", dict(list(cache.items())[-6000:]))

    # seen 정리 (90일 지난 것 삭제)
    cutoff = (now.astimezone(KST) - timedelta(days=90)).strftime("%Y-%m-%d")
    seen = {k: v for k, v in seen.items() if v >= cutoff}

    data = {
        "app": app,
        "date": today,
        "generated_at": now.astimezone(KST).isoformat(timespec="minutes"),
        "digest": digest,
        "highlights": [h["id"] for h in highlights],
        "sections": sections,
        "status": status,
        "counts": {"total": sum(len(s["items"]) for s in sections),
                   "new": sum(1 for s in sections for i in s["items"] if i["new"])},
    }
    write_json(app_dir / "seen.json", seen)
    write_json(app_dir / "latest.json", data)
    write_json(app_dir / "archive" / f"{today}.json", data)
    dates = sorted({p.stem for p in (app_dir / "archive").glob("*.json")}, reverse=True)
    write_json(app_dir / "archive" / "index.json", dates)

    page = render.app_page(data, dates)
    (app_dir / "index.html").write_text(page, "utf-8")
    (app_dir / "archive" / f"{today}.html").write_text(render.app_page(data, dates, archive=True), "utf-8")
    return data


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--apps", nargs="*", default=["ai", "semi"])
    ap.add_argument("--out", default=str(ROOT / "docs"))
    args = ap.parse_args(argv)
    out = Path(args.out)
    now = datetime.now(timezone.utc)
    results = []
    for a in args.apps:
        results.append(build_app(ROOT / "config" / f"{a}.toml", out, now))
    # 대시보드용 요약 피드 + 허브 페이지
    summary = {"generated_at": now.astimezone(KST).isoformat(timespec="minutes"), "apps": []}
    for d in results:
        by_id = {i["id"]: i for s in d["sections"] for i in s["items"]}
        summary["apps"].append({
            "id": d["app"]["id"], "title": d["app"]["title"], "date": d["date"],
            "url": f"{d['app']['id']}/", "counts": d["counts"], "digest": d["digest"],
            "highlights": [{k: by_id[h].get(k) for k in ("title", "link", "source", "tags", "ko_summary")}
                           for h in d["highlights"]],
            "errors": sum(1 for s in d["status"] if s["state"] == "error"),
        })
    for d in results:  # 지난 날짜 페이지 전부 최신 날짜 목록으로 다시 그림 + 모아보기
        archive.rebuild(out / d["app"]["id"])
    write_json(out / "summary.json", summary)
    (out / "index.html").write_text(render.hub_page(summary), "utf-8")
    (out / ".nojekyll").write_text("", "utf-8")
    bad = [s for d in results for s in d["status"] if s["state"] == "error"]
    print(f"\n완료: {[(d['app']['id'], d['counts']) for d in results]}, 실패 출처 {len(bad)}개")
    return 0


if __name__ == "__main__":
    sys.exit(main())
