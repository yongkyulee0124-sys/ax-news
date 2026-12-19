"""카드뉴스용 대표 이미지와 원문 주소 찾기 (키 없이).

이미지 순서
  1. 수집 때 받은 이미지: RSS media·유튜브 썸네일·HF 논문 썸네일·GitHub 소개 카드
  2. 기사 원문의 og:image / twitter:image (각 사이트가 공유용으로 내놓은 대표 이미지)
     - Google News 링크는 원문 주소를 먼저 풀어서 원문 페이지를 엶
     - arXiv 논문은 Hugging Face 논문 페이지의 공유 이미지를 씀 (있을 때만)
  3. 그래도 없으면 카드 화면이 자체 도식·무늬를 그림 (collector/cards.py)
이미지는 복사해 저장하지 않고 원래 주소를 그대로 걸며, 화면에 출처를 적고 원문으로 연결합니다.
결과는 docs/weekly/image_cache.json(이미지), docs/weekly/link_cache.json(풀어 낸 원문 주소)에 저장해 다시 열지 않습니다.
기사 본문은 카드 편집(PC의 Codex)에 잠깐 넘길 때만 읽고 저장소에는 남기지 않습니다.
끄려면 환경 변수 CARD_IMAGES=0.
"""
from __future__ import annotations

import base64
import html
import json
import os
import re
import urllib.parse
from pathlib import Path

from . import net

SKIP_HOSTS = ("doi.org", "news.ycombinator.com", "reddit.com")
_META = re.compile(r"<meta\s+[^>]*>", re.I)
_ATTR = re.compile(r'(\w[\w:-]*)\s*=\s*("([^"]*)"|\'([^\']*)\')')
MAX_FETCH = 40  # 한 번 실행에 새로 열어 볼 기사 수
BROWSER = {"Accept": "text/html,application/xhtml+xml", "Accept-Language": "ko,en;q=0.8",
           "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"}
LINK_CACHE = Path(__file__).resolve().parent.parent / "docs" / "weekly" / "link_cache.json"


def enabled() -> bool:
    return os.environ.get("CARD_IMAGES", "1") != "0"


def _load(p: Path) -> dict:
    try:
        return json.loads(p.read_text("utf-8")) if p.exists() else {}
    except ValueError:
        return {}


def _save(p: Path, d: dict, keep: int = 5000) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(dict(list(d.items())[-keep:]), ensure_ascii=False), "utf-8")


def _host(url: str) -> str:
    return re.sub(r"^https?://([^/]+).*$", r"\1", url or "").lower()


# ---------------------------------------------------------------- Google News 링크 → 원문 주소
def _gnews_id(link: str) -> str | None:
    m = re.search(r"news\.google\.com/(?:rss/)?(?:articles|read)/([A-Za-z0-9_-]+)", link or "")
    return m.group(1) if m else None


def _gnews_old_format(aid: str) -> str | None:
    """예전 형식은 ID 안에 원문 주소가 그대로 들어 있음."""
    try:
        raw = base64.urlsafe_b64decode(aid + "=" * (-len(aid) % 4))
    except (ValueError, TypeError):
        return None
    if b"AU_yqL" in raw[:12]:
        return None  # 새 형식 (아래 방식으로 풂)
    m = re.search(rb"https?://[\x21-\x7e]+", raw)
    return m.group(0).decode("ascii", "ignore") if m else None


def _batch_result(txt: str) -> str | None:
    for line in txt.splitlines():
        if "garturlres" not in line:
            continue
        try:
            outer = json.loads(line)
        except ValueError:
            continue
        for row in outer:
            if isinstance(row, list) and len(row) > 2 and isinstance(row[2], str) and "garturlres" in row[2]:
                try:
                    inner = json.loads(row[2])
                    return inner[1] if isinstance(inner[1], str) else None
                except (ValueError, IndexError):
                    return None
    return None


def gnews_original(link: str) -> str | None:
    """Google News 기사 링크를 원문 주소로 풀기 (뉴스 웹페이지가 스스로 쓰는 방식 그대로, 키 없음)."""
    aid = _gnews_id(link)
    if not aid:
        return None
    old = _gnews_old_format(aid)
    if old:
        return old
    sg = ts = None
    for u in (f"https://news.google.com/rss/articles/{aid}", f"https://news.google.com/articles/{aid}"):
        try:
            page = net.get(u, retries=0, headers=BROWSER).decode("utf-8", "replace")
        except Exception:  # noqa: BLE001
            continue
        a, b = re.search(r'data-n-a-sg="([^"]+)"', page), re.search(r'data-n-a-ts="([^"]+)"', page)
        if a and b:
            sg, ts = a.group(1), b.group(1)
            break
    if not sg:
        return None
    req = ["Fbv4je", '["garturlreq",[["X","X",["X","X"],null,null,1,1,"US:en",null,1,null,null,null,null,null,0,1],'
                     f'"X","X",1,[1,1,1],1,1,null,0,0,null,0],"{aid}",{ts},"{sg}"]']
    body = "f.req=" + urllib.parse.quote(json.dumps([[req]], separators=(",", ":")))
    try:
        txt = net.get("https://news.google.com/_/DotsSplashUi/data/batchexecute", data=body.encode(), method="POST", retries=0,
                      headers={**BROWSER, "Content-Type": "application/x-www-form-urlencoded;charset=UTF-8"}).decode("utf-8", "replace")
    except Exception:  # noqa: BLE001
        return None
    url = _batch_result(txt)
    return url if url and url.startswith("http") and "news.google.com" not in url else None


def original_link(it: dict, cache: dict | None = None) -> str:
    """항목의 원문 주소 (Google News 링크면 풀어서). cache: id -> 원문 주소."""
    link = it.get("link") or ""
    if not _gnews_id(link):
        return link
    if cache is not None and cache.get(it["id"]):
        return cache[it["id"]]
    url = gnews_original(link)
    if cache is not None and url:
        cache[it["id"]] = url
    return url or link


# ---------------------------------------------------------------- 페이지에서 이미지·본문 뽑기
def _og_image(page: str, base: str) -> str | None:
    for tag in _META.findall(page[:300_000]):
        attrs = {m.group(1).lower(): (m.group(3) if m.group(3) is not None else m.group(4)) for m in _ATTR.finditer(tag)}
        key = (attrs.get("property") or attrs.get("name") or "").lower()
        if key in ("og:image", "og:image:url", "og:image:secure_url", "twitter:image", "twitter:image:src") and attrs.get("content"):
            url = html.unescape(attrs["content"].strip())
            if url.startswith("//"):
                url = "https:" + url
            if url.startswith("/"):
                m = re.match(r"(https?://[^/]+)", base)
                url = (m.group(1) if m else "") + url
            if re.search(r"(logo|favicon|default|placeholder|blank|no_?image)[^/]*\.(png|jpe?g|svg|gif|webp)", url, re.I):
                continue  # 사이트 로고·기본 그림은 대표 이미지가 아님
            if url.startswith("https://") or url.startswith("http://"):
                return url
    return None


_DROP = re.compile(r"<(script|style|noscript|nav|header|footer|aside|form|figure|iframe|svg|button|select)\b[^>]*>.*?</\1>", re.I | re.S)
_BLOCK = re.compile(r"</?(p|div|br|li|h[1-6]|section|article|tr|td|blockquote)\b[^>]*>", re.I)


def page_text(page: str, limit: int = 2500) -> str:
    """기사 본문 비슷한 글만 추림 (문장으로 끝나는 40자 이상 덩어리). 모델에게 잠깐 넘길 용도."""
    m = re.search(r"<article\b[^>]*>(.*?)</article>", page, re.I | re.S)
    body = m.group(1) if m and len(m.group(1)) > 1500 else page
    body = _DROP.sub(" ", body)
    body = _BLOCK.sub("\n", body)
    body = html.unescape(re.sub(r"<[^>]+>", " ", body))
    out, seen, total = [], set(), 0
    for line in body.split("\n"):
        line = re.sub(r"\s+", " ", line).strip()
        if len(line) < 40 or line in seen or not re.search(r"[.!?다요][\"')\]]?\s*$|[.!?] ", line):
            continue
        if re.search(r"(무단|재배포|저작권|copyright|cookie|구독|newsletter|all rights reserved|기자 ?=|@[a-z0-9.-]+\.(com|kr))", line, re.I):
            continue
        seen.add(line)
        out.append(line)
        total += len(line)
        if total > limit:
            break
    return "\n".join(out)[:limit]


def _arxiv_id(link: str) -> str | None:
    m = re.search(r"arxiv\.org/(?:abs|pdf|html)/(\d{4}\.\d{4,5})", link or "")
    return m.group(1) if m else None


def fetch_page(it: dict, links: dict) -> tuple[str, str] | None:
    """(연 주소, 페이지 HTML). 열 수 없으면 None."""
    link = original_link(it, links)
    aid = _arxiv_id(link)
    if aid:
        link = f"https://huggingface.co/papers/{aid}"  # 논문은 HF 논문 페이지 (논문별 공유 이미지)
    if not link.startswith("http") or any(_host(link).endswith(h) for h in SKIP_HOSTS) or "news.google.com" in link:
        return None
    try:
        return link, net.get(link, retries=0, headers=BROWSER).decode("utf-8", "replace")
    except Exception:  # noqa: BLE001
        return None


def find_images(items: list[dict], cache_file: Path) -> None:
    """items 에 'image' 를 채움 (이미 있으면 그대로). Google News 항목은 풀어 낸 원문 주소를 'orig' 로 붙임."""
    if not enabled():
        apply_links(items)
        return
    cache, links = _load(cache_file), _load(LINK_CACHE)
    fetched = 0
    for it in items:
        if it.get("image") or fetched >= MAX_FETCH:
            pass
        elif it["id"] in cache:
            if cache[it["id"]]:
                it["image"] = cache[it["id"]]
        else:
            fetched += 1
            got = fetch_page(it, links)
            if got:  # 열리지 않은 페이지는 기록하지 않고 다음에 다시 시도
                url, page = got
                img = _og_image(page, url)
                if img and "huggingface.co/papers" in url and not re.search(r"thumbnail|social", img):
                    img = None  # HF 기본 공유 그림은 논문마다 같아서 쓰지 않음
                cache[it["id"]] = img or ""
                if img:
                    it["image"] = img
        if links.get(it["id"]):
            it["orig"] = links[it["id"]]
    _save(cache_file, cache)
    _save(LINK_CACHE, links)
    print(f"  [이미지] 새로 확인 {fetched}건, 원문 주소 {sum(1 for i in items if i.get('orig'))}건")


def apply_links(items: list[dict]) -> None:
    links = _load(LINK_CACHE)
    for it in items:
        if links.get(it["id"]):
            it["orig"] = links[it["id"]]


def card_texts(items: list[dict], limit: int = 2500) -> dict[str, str]:
    """카드 편집용 본문 발췌 {id: 글}. 저장하지 않음 (기사 저작권)."""
    links = _load(LINK_CACHE)
    out = {}
    for it in items:
        if it.get("kind") == "video":
            continue
        got = fetch_page(it, links)
        if got:
            t = page_text(got[1], limit)
            if len(t) > 120:
                out[it["id"]] = t
    _save(LINK_CACHE, links)
    return out
