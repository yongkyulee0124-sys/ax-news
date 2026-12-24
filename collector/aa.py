"""Artificial Analysis(https://artificialanalysis.ai/) 모델 벤치마크 점수.

- 무료 Data API: GET https://artificialanalysis.ai/api/v2/language/models/free, 헤더 x-api-key (무료 키, 하루 100번).
  키는 AA_API_KEY 환경 변수(GitHub Secrets 또는 집 PC)로만 받음. 없으면 저장된 표만 씀.
- 12시간에 한 번 받아 docs/weekly/aa_models.json 에 숫자만 저장 (모델 이름·지능 지수·가격·출시일).
- 쓰는 곳: 새 모델 소식 고르기 가산점, 카드·하이라이트 정리 때 모델에 넘기는 근거, 주간 AI 페이지의 '모델 순위' 칸과 소식 옆 점수.
- 무료 API 는 출처 표시가 조건이라 점수가 보이는 곳마다 'Artificial Analysis' 링크를 붙임.
"""
from __future__ import annotations

import json
import os
import re
import time
from datetime import date, datetime
from pathlib import Path

from . import net

URL = "https://artificialanalysis.ai/api/v2/language/models/free"
SITE = "https://artificialanalysis.ai/"
CACHE = Path(__file__).resolve().parent.parent / "docs" / "weekly" / "aa_models.json"
REFRESH_H = 12
_DATA: list[dict] | None = None
_FETCHED: float = 0.0


def _num(v):
    try:
        return round(float(v), 1)
    except (TypeError, ValueError):
        return None


def _fetch(key: str) -> list[dict]:
    out, page = [], 1
    while page <= 5:
        d = net.get_json(f"{URL}?page={page}", headers={"x-api-key": key}, retries=1)
        for m in d.get("data") or []:
            ev = m.get("evaluations") or {}
            pr = m.get("pricing") or {}
            ii = _num(ev.get("artificial_analysis_intelligence_index"))
            if ii is None:
                continue
            out.append({"name": str(m.get("name") or "")[:80], "creator": str((m.get("model_creator") or {}).get("name") or "")[:40],
                        "release": str(m.get("release_date") or "")[:10], "ii": ii,
                        "price_in": _num(pr.get("price_1m_input_tokens")), "price_out": _num(pr.get("price_1m_output_tokens"))})
        if not (d.get("pagination") or {}).get("has_more"):
            break
        page += 1
    return out


def models() -> list[dict]:
    """지능 지수 높은 순, rank 붙여서."""
    global _DATA, _FETCHED
    if _DATA is not None:
        return _DATA
    cached = {}
    if CACHE.exists():
        try:
            cached = json.loads(CACHE.read_text("utf-8"))
        except ValueError:
            cached = {}
    rows, fetched = cached.get("models") or [], float(cached.get("fetched") or 0)
    key = os.environ.get("AA_API_KEY")
    if key and time.time() - fetched > REFRESH_H * 3600 and os.environ.get("AA_OFF") != "1":
        try:
            new = _fetch(key)
            if new:
                rows, fetched = new, time.time()
                CACHE.parent.mkdir(parents=True, exist_ok=True)
                CACHE.write_text(json.dumps({"source": SITE, "note": "Artificial Analysis 무료 API, 출처 표시 조건",
                                             "fetched": fetched, "models": rows}, ensure_ascii=False, indent=0), "utf-8")
                print(f"  [Artificial Analysis] 모델 {len(rows)}개 받음")
        except Exception as ex:  # noqa: BLE001
            print(f"  [Artificial Analysis 건너뜀] {str(ex)[:120]}")
    rows = sorted(rows, key=lambda r: -r["ii"])
    for i, r in enumerate(rows, 1):
        r["rank"] = i
    _DATA, _FETCHED = rows, fetched
    return rows


def as_of() -> str:
    models()
    return datetime.fromtimestamp(_FETCHED).strftime("%m/%d") if _FETCHED else ""


_VARIANT = re.compile(r"\b(opus|sonnet|haiku|fable|pro|flash|lite|mini|nano|ultra|max|turbo|instant|thinking|reasoning|coder|vl)\b", re.I)


def lookup(title: str) -> dict | None:
    """소식 제목에 나온 모델과 맞는 항목 (같은 모델이 설정별로 여럿이면 지수가 가장 높은 것)."""
    from .axpick import model_key
    k = model_key(title or "")
    rows = models()
    if not k or not rows:
        return None
    hits = [r for r in rows if model_key(r["name"]) == k]
    if not hits:
        return None
    want = {v.lower() for v in _VARIANT.findall(title or "")}
    if want:
        narrowed = [r for r in hits if want & {v.lower() for v in _VARIANT.findall(r["name"])}]
        hits = narrowed or hits
    best = max(hits, key=lambda r: r["ii"])
    return dict(best, n=len(rows))


def bonus(title: str) -> int:
    """새 모델 소식 고를 때 더하는 점수: 지능 지수 상위권이면 더."""
    r = lookup(title)
    if not r:
        return 0
    return 6 if r["rank"] <= 5 else 3 if r["rank"] <= 15 else 0


def fact(title: str) -> str:
    """모델에 넘기는 근거 한 줄 (없으면 빈 문자열)."""
    r = lookup(title)
    if not r:
        return ""
    price = f", 100만 토큰당 입력 ${r['price_in']}·출력 ${r['price_out']}" if r.get("price_in") is not None and r.get("price_out") is not None else ""
    return (f"Artificial Analysis({as_of()} 기준): {r['name']} 지능 지수 {r['ii']}, 전체 {r['n']}개 중 {r['rank']}위{price}")


def top(n: int = 8, new_days: int = 30) -> list[dict]:
    today = date.today()
    out = []
    for r in models()[:n]:
        try:
            new = (today - date.fromisoformat(r["release"])).days <= new_days
        except ValueError:
            new = False
        out.append(dict(r, new=new))
    return out
