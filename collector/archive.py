"""지난 날짜 페이지 다시 만들기.

매일 수집 뒤 모든 날짜 페이지(<앱>/archive/YYYY-MM-DD.html)를 최신 날짜 목록으로 다시 그려
날짜 선택과 이전·다음 날 링크가 늘 맞게 하고, <앱>/archive/index.html(지난 날짜 모아보기)을 만듭니다.

사용:  python -m collector.archive           # ai, semi 모두 (collector.build 가 끝에 자동으로 부름)
"""
from __future__ import annotations

import argparse
import json
from datetime import date
from pathlib import Path

from . import render

ROOT = Path(__file__).resolve().parent.parent


def rebuild(app_dir: Path) -> int:
    arch = app_dir / "archive"
    files = sorted(arch.glob("????-??-??.json"), reverse=True)
    if not files:
        return 0
    dates = [f.stem for f in files]
    rows = []
    for f in files:
        try:
            data = json.loads(f.read_text("utf-8"))
        except (OSError, ValueError):
            continue
        (arch / f"{f.stem}.html").write_text(render.app_page(data, dates, archive=True), "utf-8")
        by_id = {i["id"]: i for s in data["sections"] for i in s["items"]}
        d = date.fromisoformat(data["date"])
        y, w, _ = d.isocalendar()
        rows.append({"date": data["date"], "wd": d.weekday(), "week": f"{y}-W{w:02d}",
                     "new": data["counts"]["new"], "total": data["counts"]["total"],
                     "highlights": [by_id[h] for h in data.get("highlights", []) if h in by_id]})
        app = data["app"]
    (arch / "index.html").write_text(render.archive_index(app, rows), "utf-8")
    # 오늘 페이지도 최신 날짜 목록으로
    latest = app_dir / "latest.json"
    if latest.exists():
        (app_dir / "index.html").write_text(render.app_page(json.loads(latest.read_text("utf-8")), dates), "utf-8")
    return len(rows)


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apps", nargs="*", default=["ai", "semi"])
    ap.add_argument("--out", default=str(ROOT / "docs"))
    a = ap.parse_args(argv)
    for app in a.apps:
        n = rebuild(Path(a.out) / app)
        print(f"[{app}] 지난 날짜 {n}일 → {app}/archive/")


if __name__ == "__main__":
    main()
