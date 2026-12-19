"""카드뉴스용 대표 이미지 찾기 (키 없이).

순서: 수집 때 받은 이미지(RSS media·HF 썸네일·GitHub 소개 카드) → 기사 페이지의 og:image / twitter:image.
기사 페이지는 카드로 뽑힌 항목만 열어 보고, 결과는 docs/weekly/image_cache.json 에 저장해 다시 열지 않습니다.
이미지는 각 출처의 것이라 화면에 출처를 함께 적고 원문으로 연결합니다. 끄려면 환경 변수 CARD_IMAGES=0.
"""
from __future__ import annotations

import html
import json
import os
import re
from pathlib import Path

from . import net

SKIP_HOSTS = ("news.google.com", "arxiv.org", "export.arxiv.org", "doi.org", "news.ycombinator.com")
_META = re.compile(r"<meta\s+[^>]*>", re.I)
_ATTR = re.compile(r'(\w[\w:-]*)\s*=\s*("([^"]*)"|\'([^\']*)\')')
MAX_FETCH = 40  # 한 번 실행에 새로 열어 볼 기사 수


def enabled() -> bool:
    return os.environ.get("CARD_IMAGES", "1") != "0"


def _og_image(page: str, base: str) -> str | None:
    for tag in _META.findall(page[:200_000]):
        attrs = {m.group(1).lower(): (m.group(3) if m.group(3) is not None else m.group(4)) for m in _ATTR.finditer(tag)}
        key = (attrs.get("property") or attrs.get("name") or "").lower()
        if key in ("og:image", "og:image:url", "og:image:secure_url", "twitter:image", "twitter:image:src") and attrs.get("content"):
            url = html.unescape(attrs["content"].strip())
            if url.startswith("//"):
                url = "https:" + url
            if url.startswith("/"):
                m = re.match(r"(https?://[^/]+)", base)
                url = (m.group(1) if m else "") + url
            if url.startswith("https://") or url.startswith("http://"):
                return url
    return None


def find_images(items: list[dict], cache_file: Path) -> None:
    """items 에 'image' 를 채움 (이미 있으면 그대로)."""
    if not enabled():
        return
    try:
        cache = json.loads(cache_file.read_text("utf-8")) if cache_file.exists() else {}
    except ValueError:
        cache = {}
    fetched = 0
    for it in items:
        if it.get("image"):
            continue
        if it["id"] in cache:
            if cache[it["id"]]:
                it["image"] = cache[it["id"]]
            continue
        link = it.get("link") or ""
        host = re.sub(r"^https?://([^/]+).*$", r"\1", link)
        if not link.startswith("http") or any(host.endswith(h) for h in SKIP_HOSTS) or fetched >= MAX_FETCH:
            continue
        fetched += 1
        try:
            page = net.get(link, retries=0, headers={"Accept": "text/html", "User-Agent": "Mozilla/5.0 (compatible; ax-news/1.0)"}).decode("utf-8", "replace")
        except Exception:  # noqa: BLE001  (열리지 않은 페이지는 기록하지 않고 다음에 다시 시도)
            continue
        img = _og_image(page, link)
        cache[it["id"]] = img or ""
        if img:
            it["image"] = img
    cache_file.parent.mkdir(parents=True, exist_ok=True)
    cache_file.write_text(json.dumps(dict(list(cache.items())[-5000:]), ensure_ascii=False), "utf-8")
    print(f"  [이미지] 새로 확인 {fetched}건")
