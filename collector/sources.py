"""출처별 수집기. 모두 공개·무료 출처이며, 키가 필요한 출처는 키가 없으면 건너뛴다."""
from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import time
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone

from . import net
from .feeds import clean, parse_date, parse_feed


class SkipSource(Exception):
    """키가 없는 등 의도적으로 건너뛰는 경우."""


def make_id(*parts: str) -> str:
    return hashlib.sha1("|".join(p or "" for p in parts).encode()).hexdigest()[:16]


def item(title, link, summary, published, source, kind, **extra):
    return {
        "id": make_id(kind, link or title),
        "title": title,
        "link": link,
        "summary": summary or "",
        "published": published.isoformat() if isinstance(published, datetime) else published,
        "source": source,
        "kind": kind,
        **({"extra": extra} if extra else {}),
    }


# ---------------------------------------------------------------- RSS / Atom
def rss(cfg, ctx):
    raw = net.get(cfg["url"], retries=1,
                  headers={"Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml"})
    out = []
    for e in parse_feed(raw):
        if not e["title"] or not e["link"]:
            continue
        it = item(e["title"], e["link"], e["summary"], e["published"],
                  cfg.get("name") or e["source_name"] or "RSS", cfg.get("kind", "news"))
        if e.get("image"):
            it["image"] = e["image"]
        out.append(it)
    return out


# ---------------------------------------------------------------- Google News 검색 RSS
def gnews(cfg, ctx):
    lang = cfg.get("lang", "en")
    loc = {"ko": ("ko", "KR", "KR:ko"), "en": ("en-US", "US", "US:en")}[lang]
    q = cfg["query"]
    if "when:" not in q:
        q += f" when:{cfg.get('when', '2d')}"
    url = ("https://news.google.com/rss/search?" + urllib.parse.urlencode(
        {"q": q, "hl": loc[0], "gl": loc[1], "ceid": loc[2]}))
    raw = net.get(url)
    out = []
    for e in parse_feed(raw):
        title = e["title"]
        src = e["source_name"]
        if src and title.endswith(" - " + src):
            title = title[: -len(src) - 3]
        out.append(item(title, e["link"], "", e["published"],
                        src or "Google News", cfg.get("kind", "news"), via="Google News"))
    return out


# ---------------------------------------------------------------- arXiv
_ARXIV_LAST = [0.0]


def arxiv(cfg, ctx):
    wait = 3.2 - (time.time() - _ARXIV_LAST[0])  # arXiv 이용 규칙: 3초 간격
    if wait > 0:
        time.sleep(wait)
    _ARXIV_LAST[0] = time.time()
    params = {
        "search_query": cfg["query"],
        "sortBy": "submittedDate",
        "sortOrder": "descending",
        "max_results": str(cfg.get("max_results", 50)),
    }
    url = "https://export.arxiv.org/api/query?" + urllib.parse.urlencode(params)
    root = ET.fromstring(net.get(url))
    ns = {"a": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}
    out = []
    for e in root.findall("a:entry", ns):
        title = clean(e.findtext("a:title", "", ns), 300)
        link = (e.findtext("a:id", "", ns) or "").strip().replace("http://", "https://")
        if not title or "arxiv.org/api/errors" in link:
            continue
        authors = [clean(a.findtext("a:name", "", ns), 80) for a in e.findall("a:author", ns)]
        cat = e.find("arxiv:primary_category", ns)
        out.append(item(
            title, re.sub(r"v\d+$", "", link), clean(e.findtext("a:summary", "", ns)),
            parse_date(e.findtext("a:published", "", ns)), "arXiv", "paper",
            authors=", ".join(authors[:4]) + (" 외" if len(authors) > 4 else ""),
            category=cat.get("term") if cat is not None else None,
        ))
    return out


# ---------------------------------------------------------------- Crossref (저널 논문, 키 불필요)
def crossref(cfg, ctx):
    since = (ctx["now"] - timedelta(days=cfg.get("days", 30))).strftime("%Y-%m-%d")
    filt = [f"from-pub-date:{since}", "type:journal-article"]
    if cfg.get("issn"):
        filt += [f"issn:{i}" for i in cfg["issn"]]
    params = {
        "filter": ",".join(filt),
        "sort": "published",
        "order": "desc",
        "rows": str(cfg.get("rows", 40)),
        "select": "DOI,title,container-title,published,published-online,created,author,abstract,URL",
    }
    if cfg.get("query"):
        params["query.bibliographic"] = cfg["query"]
    mail = os.environ.get("CROSSREF_MAILTO")
    if mail:
        params["mailto"] = mail
    data = net.get_json("https://api.crossref.org/works?" + urllib.parse.urlencode(params))
    out = []
    for w in data.get("message", {}).get("items", []):
        title = clean(" ".join(w.get("title") or []), 300)
        if not title:
            continue
        parts = ((w.get("published-online") or w.get("created") or w.get("published") or {})
                 .get("date-parts") or [[None]])
        p = parts[0]
        pub = None
        if p and p[0]:
            pub = datetime(p[0], (p[1] if len(p) > 1 else 1) or 1, (p[2] if len(p) > 2 else 1) or 1, tzinfo=timezone.utc)
        authors = [" ".join(filter(None, [a.get("given"), a.get("family")])) for a in (w.get("author") or [])]
        journal = clean(" ".join(w.get("container-title") or []), 120)
        out.append(item(title, w.get("URL") or f"https://doi.org/{w.get('DOI')}",
                        clean(w.get("abstract")), pub, journal or "Crossref", "paper",
                        authors=", ".join(authors[:4]) + (" 외" if len(authors) > 4 else ""),
                        doi=w.get("DOI")))
    return out


# ---------------------------------------------------------------- Hugging Face Daily Papers
def hf_daily(cfg, ctx):
    data = net.get_json(f"https://huggingface.co/api/daily_papers?limit={cfg.get('limit', 50)}")
    out = []
    for d in data if isinstance(data, list) else []:
        p = d.get("paper") or d
        pid = p.get("id")
        title = clean(p.get("title") or d.get("title"), 300)
        if not title or not pid:
            continue
        pub = parse_date(d.get("publishedAt") or p.get("publishedAt"))
        it = item(title, f"https://huggingface.co/papers/{pid}", clean(p.get("summary")),
                  pub, "HF Daily Papers", "paper",
                  upvotes=p.get("upvotes", 0), arxiv=f"https://arxiv.org/abs/{pid}")
        if p.get("thumbnail") or d.get("thumbnail"):
            it["image"] = p.get("thumbnail") or d.get("thumbnail")
        out.append(it)
    return out


# ---------------------------------------------------------------- Hacker News (Algolia)
def hackernews(cfg, ctx):
    since = int((ctx["now"] - timedelta(days=cfg.get("days", 2))).timestamp())
    params = {
        "query": cfg.get("query", ""),
        "tags": "story",
        "numericFilters": f"points>={cfg.get('min_points', 100)},created_at_i>{since}",
        "hitsPerPage": "50",
    }
    data = net.get_json("https://hn.algolia.com/api/v1/search?" + urllib.parse.urlencode(params))
    out = []
    for h in data.get("hits", []):
        title = clean(h.get("title"), 300)
        if not title:
            continue
        hn = f"https://news.ycombinator.com/item?id={h.get('objectID')}"
        out.append(item(title, h.get("url") or hn, "", parse_date(h.get("created_at")),
                        "Hacker News", "discussion", points=h.get("points"),
                        comments=h.get("num_comments"), discussion=hn))
    return out


# ---------------------------------------------------------------- GitHub 신규 인기 저장소
def github(cfg, ctx):
    since = (ctx["now"] - timedelta(days=cfg.get("days", 7))).strftime("%Y-%m-%d")
    q = f"{cfg['query']} created:>={since}"
    hdr = {"Accept": "application/vnd.github+json"}
    tok = os.environ.get("GITHUB_TOKEN")
    if tok:
        hdr["Authorization"] = f"Bearer {tok}"
    api = os.environ.get("GITHUB_API_URL", "https://api.github.com")
    data = net.get_json(f"{api}/search/repositories?" + urllib.parse.urlencode(
        {"q": q, "sort": "stars", "order": "desc", "per_page": str(cfg.get("limit", 15))}), headers=hdr)
    out = []
    for r in data.get("items", []):
        it = item(r["full_name"], r["html_url"], clean(r.get("description"), 300),
                  parse_date(r.get("created_at")), "GitHub", "repo",
                  stars=r.get("stargazers_count"), language=r.get("language"))
        it["image"] = f"https://opengraph.githubassets.com/1/{r['full_name']}"  # GitHub 공식 소개 카드 이미지
        out.append(it)
    return out


# ---------------------------------------------------------------- EPO OPS (특허, 무료 키 필요)
_EPO_TOKEN = {}


def _epo_token():
    key, sec = os.environ.get("EPO_OPS_KEY"), os.environ.get("EPO_OPS_SECRET")
    if not key or not sec:
        raise SkipSource("EPO_OPS_KEY/EPO_OPS_SECRET 없음")
    if _EPO_TOKEN.get("exp", 0) > time.time():
        return _EPO_TOKEN["tok"]
    basic = base64.b64encode(f"{key}:{sec}".encode()).decode()
    raw = net.get("https://ops.epo.org/3.2/auth/accesstoken",
                  headers={"Authorization": f"Basic {basic}",
                           "Content-Type": "application/x-www-form-urlencoded"},
                  data=b"grant_type=client_credentials", method="POST")
    d = json.loads(raw)
    _EPO_TOKEN.update(tok=d["access_token"], exp=time.time() + int(d.get("expires_in", 1200)) - 60)
    return _EPO_TOKEN["tok"]


def epo(cfg, ctx):
    tok = _epo_token()
    start = (ctx["now"] - timedelta(days=cfg.get("days", 14))).strftime("%Y%m%d")
    end = ctx["now"].strftime("%Y%m%d")
    q = f'({cfg["query"]}) and pd within "{start} {end}"'
    url = ("https://ops.epo.org/3.2/rest-services/published-data/search/biblio?"
           + urllib.parse.urlencode({"q": q, "Range": f"1-{cfg.get('limit', 25)}"}))
    try:
        raw = net.get(url, headers={"Authorization": f"Bearer {tok}", "Accept": "application/xml"}, retries=1)
    except RuntimeError as e:
        if "404" in str(e):  # 결과 없음
            return []
        raise
    root = ET.fromstring(raw)

    def L(el):
        return el.tag.rsplit("}", 1)[-1]

    out = []
    for doc in root.iter():
        if L(doc) != "exchange-document":
            continue
        cc, num, kind = doc.get("country"), doc.get("doc-number"), doc.get("kind")
        titles, abstracts, applicants, date = {}, {}, [], None
        for el in doc.iter():
            t = L(el)
            if t == "invention-title":
                titles[el.get("lang", "en")] = "".join(el.itertext())
            elif t == "abstract":
                abstracts[el.get("lang", "en")] = " ".join(el.itertext())
            elif t == "applicant" and el.get("data-format") == "epodoc":
                applicants.append(" ".join(el.itertext()).strip())
            elif t == "publication-reference":
                for did in el.iter():
                    if L(did) == "date" and did.text:
                        date = date or did.text
        title = titles.get("en") or next(iter(titles.values()), "")
        if not title:
            continue
        pub = datetime.strptime(date, "%Y%m%d").replace(tzinfo=timezone.utc) if date else None
        pn = f"{cc}{num}{kind or ''}"
        out.append(item(clean(title, 300), f"https://worldwide.espacenet.com/patent/search?q=pn%3D{cc}{num}",
                        clean(abstracts.get("en") or next(iter(abstracts.values()), "")),
                        pub, "EPO (Espacenet)", "patent",
                        number=pn, applicants=", ".join(dict.fromkeys(a.rstrip(" ,") for a in applicants[:3]))))
    return out


REGISTRY = {
    "rss": rss,
    "gnews": gnews,
    "arxiv": arxiv,
    "crossref": crossref,
    "hf_daily": hf_daily,
    "hackernews": hackernews,
    "github": github,
    "epo": epo,
}
