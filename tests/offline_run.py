"""네트워크 없이 출처 형식을 흉내 낸 가짜 응답으로 전체 파이프라인을 돌려 본다.
사용: python -m tests.offline_run /tmp/out
"""
import json
import sys
from datetime import datetime, timedelta, timezone

from collector import build, net

NOW = datetime.now(timezone.utc)


def rfc(d):
    return d.strftime("%a, %d %b %Y %H:%M:%S +0000")


def rss(title_prefix, n=4, source=None):
    items = "".join(
        f"<item><title>{title_prefix} {i} - wafer overlay metrology with CD-SEM{(' - ' + source) if source else ''}</title>"
        f"<link>https://example.com/{title_prefix.replace(' ', '')}/{i}</link>"
        f"<description><![CDATA[<p>Dark-field inspection and EUV news item {i} &amp; more.</p>]]></description>"
        f"<pubDate>{rfc(NOW - timedelta(hours=5 * i))}</pubDate>"
        + (f'<source url="https://src.example">{source}</source>' if source else "") + "</item>"
        for i in range(n))
    return f'<?xml version="1.0"?><rss version="2.0"><channel><title>x</title>{items}</channel></rss>'.encode()


def atom_arxiv():
    ents = "".join(
        f"<entry><id>http://arxiv.org/abs/2612.0{i}123v1</id><title>Deep learning for overlay metrology {i}</title>"
        f"<summary>We propose an LLM agent for scatterometry and defect inspection on wafers.</summary>"
        f"<published>{(NOW - timedelta(days=i)).strftime('%Y-%m-%dT%H:%M:%SZ')}</published>"
        f"<author><name>A. Kim</name></author><author><name>B. Lee</name></author>"
        f'<arxiv:primary_category xmlns:arxiv="http://arxiv.org/schemas/atom" term="physics.optics"/></entry>'
        for i in range(3))
    return f'<feed xmlns="http://www.w3.org/2005/Atom">{ents}</feed>'.encode()


def fake(url, data, headers):
    if "arxiv.org" in url:
        return atom_arxiv()
    if "news.google.com" in url:
        return rss("구글뉴스 반도체 계측", 3, source="전자신문")
    if "crossref.org" in url:
        d = NOW - timedelta(days=3)
        return json.dumps({"message": {"items": [{"DOI": "10.1117/1.JMM.1", "title": ["Optical critical dimension metrology review"],
                           "container-title": ["J. Micro/Nanopatterning"], "published": {"date-parts": [[d.year, d.month, d.day]]},
                           "author": [{"given": "C", "family": "Park"}], "URL": "https://doi.org/10.1117/1.JMM.1"}]}}).encode()
    if "huggingface.co/api/daily_papers" in url:
        return json.dumps([{"publishedAt": NOW.isoformat(), "paper": {"id": f"2612.1{i}", "title": f"Agentic document generation {i}",
                            "summary": "An LLM agent that writes slides.", "upvotes": 10 * i}} for i in range(4)]).encode()
    if "hn.algolia.com" in url:
        return json.dumps({"hits": [{"objectID": "1", "title": "New open-weight LLM beats GPT", "url": "https://example.com/hn",
                                     "created_at": NOW.isoformat(), "points": 420, "num_comments": 133}]}).encode()
    if "/search/repositories" in url:
        return json.dumps({"items": [{"full_name": "foo/agent-kit", "html_url": "https://github.com/foo/agent-kit",
                                      "description": "MCP agent toolkit", "created_at": NOW.isoformat(),
                                      "stargazers_count": 900, "language": "Python"}]}).encode()
    if "semiwiki" in url:
        raise RuntimeError("HTTP 403 (가짜 실패)")
    return rss(url.split("/")[2], 3)


if __name__ == "__main__":
    net.set_override(fake)
    sys.exit(build.main(["--out", sys.argv[1] if len(sys.argv) > 1 else "/tmp/ax-out"]))
