"""Thin arXiv API client (boilerplate). The arXiv MCP server's tools and the Phase 1 raw loop both wrap it.

Both functions RAISE on failure (network error, bad id). Turning that into something the model
can read is the caller's job (run_tool in Phase 1, ToolError in the MCP server).

Run this file directly for a self-check: python mcp_servers/arxiv/arxiv_client.py
"""

import hashlib
import threading
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

API = "https://export.arxiv.org/api/query"
CACHE_DIR = Path(__file__).resolve().parents[2] / "data" / "cache" / "arxiv"
NS = {"a": "http://www.w3.org/2005/Atom"}
USER_AGENT = "PaperTrail/0.1 (learning project)"
MIN_INTERVAL = 3.0  # arXiv asks for at most one request every 3 seconds

_last_request = 0.0
_lock = threading.Lock()  # MCP runs sync tools on worker threads; without this, parallel calls break the 3 s limit
network_calls = 0  # counts real HTTP requests, so the self-check can prove the cache works


def _get(params: dict) -> ET.Element:
    """Fetch an API URL, served from disk cache when we've seen it before."""
    global _last_request, network_calls
    url = f"{API}?{urllib.parse.urlencode(params)}"
    path = CACHE_DIR / f"{hashlib.sha256(url.encode()).hexdigest()}.xml"
    with _lock:
        if not path.exists():
            time.sleep(max(0.0, MIN_INTERVAL - (time.monotonic() - _last_request)))
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=30) as resp:
                body = resp.read()
            _last_request = time.monotonic()
            network_calls += 1
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(body)
    return ET.fromstring(path.read_bytes())


def _entry(e: ET.Element) -> dict:
    text = lambda tag: " ".join((e.findtext(tag, "", NS)).split())  # collapse arXiv's hard line wraps
    return {
        "id": text("a:id").rsplit("/abs/", 1)[-1],
        "title": text("a:title"),
        "authors": [a.findtext("a:name", "", NS) for a in e.findall("a:author", NS)],
        "published": text("a:published")[:10],
        "categories": [c.get("term") for c in e.findall("a:category", NS)],  # e.g. ["cs.CL", "cs.LG"]
        "abstract": text("a:summary"),
        "url": text("a:id"),
    }


def search(query: str, max_results: int = 5, category: str | None = None) -> list[dict]:
    """Search arXiv by keywords, optionally inside one category (e.g. "cs.CL", "q-bio.GN").
    Returns id, title, authors, published date, categories and url (no abstract)."""
    # shortcut: words are ANDed across all fields; no field syntax (ti:, au:), add it if the agent needs it
    q = " AND ".join(f"all:{w}" for w in query.split())
    if category:
        q += f" AND cat:{category}"
    root = _get({"search_query": q, "start": 0, "max_results": max_results})
    return [{k: v for k, v in _entry(e).items() if k != "abstract"} for e in root.findall("a:entry", NS)]


def get_abstract(arxiv_id: str) -> dict:
    """Fetch one paper's metadata and abstract. Raises ValueError if the id doesn't exist."""
    arxiv_id = arxiv_id.strip().removeprefix("arXiv:").rsplit("/abs/", 1)[-1]
    entries = _get({"id_list": arxiv_id}).findall("a:entry", NS)
    # arXiv signals a bad id either with no entry or with an entry whose id points at /api/errors
    if not entries or "/api/errors" in entries[0].findtext("a:id", "", NS):
        raise ValueError(f"no arXiv paper with id {arxiv_id!r}")
    return _entry(entries[0])


if __name__ == "__main__":
    paper = get_abstract("2305.13245")  # the GQA paper
    assert "GQA" in paper["title"], paper["title"]
    assert paper["abstract"] and paper["authors"], paper

    results = search("grouped query attention", max_results=3)
    assert results and all({"id", "title", "url", "categories"} <= r.keys() for r in results), results

    bio = search("attention", max_results=3, category="q-bio.GN")
    assert bio and all("q-bio.GN" in r["categories"] for r in bio), bio

    try:
        get_abstract("0000.00000")
        raise AssertionError("bad id should raise")
    except ValueError:
        pass

    print(f"ok: {paper['title']!r}, {len(results)} search results, {network_calls} network calls")
