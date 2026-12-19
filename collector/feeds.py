"""RSS 2.0 / Atom 파서 (feedparser 없이)."""
from __future__ import annotations

import html
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

_TAG = re.compile(r"<[^>]+>")
_WS = re.compile(r"\s+")


def clean(text: str | None, limit: int = 600) -> str:
    if not text:
        return ""
    t = html.unescape(_TAG.sub(" ", text))
    t = _WS.sub(" ", t).strip()
    return (t[: limit - 1] + "…") if len(t) > limit else t


def parse_date(s: str | None) -> datetime | None:
    if not s:
        return None
    s = s.strip()
    try:
        d = parsedate_to_datetime(s)
    except (TypeError, ValueError, IndexError):
        d = None
    if d is None:
        for fmt in ("%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%dT%H:%M:%S.%f%z", "%Y-%m-%d"):
            try:
                d = datetime.strptime(s.replace("Z", "+00:00"), fmt)
                break
            except ValueError:
                continue
    if d is None:
        try:
            d = datetime.fromisoformat(s.replace("Z", "+00:00"))
        except ValueError:
            return None
    if d.tzinfo is None:
        d = d.replace(tzinfo=timezone.utc)
    return d.astimezone(timezone.utc)


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _child(el, name):
    for c in el:
        if _local(c.tag) == name:
            return c
    return None


def _text(el, *names):
    for n in names:
        c = _child(el, n)
        if c is not None and (c.text or "").strip():
            return c.text
    return None


_IMG_SRC = re.compile(r'<img[^>]+src="(https?://[^"]+)"', re.I)


def _image(e) -> str | None:
    """피드가 주는 대표 이미지: media:content / media:thumbnail / enclosure / 본문 첫 <img>."""
    for c in e.iter():
        name = _local(c.tag)
        url = c.get("url") or c.get("href")
        if name in ("thumbnail", "content") and url and c.get("medium", "image") == "image" \
                and not (c.get("type") or "image").startswith(("video", "audio")):
            if re.search(r"\.(jpe?g|png|webp|gif)(\?|$)", url, re.I) or c.get("medium") == "image" or name == "thumbnail":
                return url
        if name == "enclosure" and url and (c.get("type") or "").startswith("image"):
            return url
    for n in ("encoded", "content", "description", "summary"):
        c = _child(e, n)
        if c is not None and c.text:
            m = _IMG_SRC.search(c.text)
            if m:
                return html.unescape(m.group(1))
    return None


def parse_feed(raw: bytes) -> list[dict]:
    """RSS/Atom 원문을 [{title, link, summary, published, source, image}] 로 변환."""
    root = ET.fromstring(raw)
    items = []
    kind = _local(root.tag)
    if kind == "feed":  # Atom
        entries = [e for e in root if _local(e.tag) == "entry"]
    else:
        chan = _child(root, "channel")
        base = chan if chan is not None else root
        entries = [e for e in base.iter() if _local(e.tag) == "item"]
    for e in entries:
        title = clean(_text(e, "title"), 300)
        link = None
        for c in e:
            if _local(c.tag) == "link":
                link = c.get("href") or (c.text or "").strip() or None
                if c.get("rel") in (None, "alternate") and link:
                    break
        summary = clean(_text(e, "description", "summary", "content", "encoded"))
        pub = parse_date(_text(e, "pubDate", "published", "updated", "date"))
        src = _child(e, "source")
        items.append({
            "title": title,
            "link": link,
            "summary": summary,
            "published": pub,
            "source_name": clean(src.text, 80) if src is not None and src.text else None,
            "image": _image(e),
        })
    return items
