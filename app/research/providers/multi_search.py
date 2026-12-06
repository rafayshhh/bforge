"""Real-time multi-source search provider aggregating Web, Academic DBs, and Historical Archives."""

from concurrent.futures import ThreadPoolExecutor, as_completed
import html
import logging
import os
import re
import threading
import time
import urllib.parse
import xml.etree.ElementTree as ET
from typing import Dict, List, Tuple

import requests

from app.research.models import SearchLandscape, SearchResult
from app.research.providers.base import SearchProvider
from app.research.providers.gemini_search import GeminiSearchProvider

logger = logging.getLogger(__name__)

_USER_AGENT = "BForge-ResearchStudio/1.0 (+https://github.com/bforge)"
_REAL_REQUESTS_GET = requests.get
_CACHE_TTL_SECONDS = 300.0
_CACHE_MAX_ENTRIES = 64
_CACHE_LOCK = threading.Lock()
_SEARCH_CACHE: Dict[Tuple[str, str, int], Tuple[float, SearchLandscape]] = {}


class MultiSourceSearchProvider(SearchProvider):
    """Queries live Web, OpenAlex, Semantic Scholar, arXiv, Crossref, and Archives concurrently."""

    VALID_SCOPES = ("all", "academic", "archives", "web")

    def __init__(
        self,
        scope: str = "all",
        timeout: float = 7.0,
        include_gemini_grounding: bool = True,
    ):
        s = (scope or "all").lower().strip()
        self.scope = s if s in self.VALID_SCOPES else "all"
        self.timeout = timeout
        self.include_gemini_grounding = include_gemini_grounding
        self._session = requests.Session()
        self._session.headers.update({"User-Agent": _USER_AGENT})

    @classmethod
    def clear_cache(cls) -> None:
        """Clears the in-memory search result TTL cache."""
        with _CACHE_LOCK:
            _SEARCH_CACHE.clear()

    def _http_get(self, url: str, **kwargs):
        get_fn = self._session.get if requests.get is _REAL_REQUESTS_GET else requests.get
        return get_fn(url, **kwargs)

    def search(self, query: str, num_results: int = 16) -> SearchLandscape:
        """Executes real-time searches across enabled source channels in parallel with TTL caching."""
        norm_q = (query or "").strip().lower()
        cache_key = (self.scope, norm_q, num_results)
        now = time.monotonic()
        with _CACHE_LOCK:
            cached = _SEARCH_CACHE.get(cache_key)
            if cached and (now - cached[0]) < _CACHE_TTL_SECONDS:
                return cached[1].model_copy(deep=True)
        tasks = []
        if self.scope in ("all", "web"):
            tasks.append(("wikipedia", lambda: self._search_wikipedia(query)))
            tasks.append(("duckduckgo", lambda: self._search_duckduckgo(query)))
            if self.include_gemini_grounding and os.getenv("GEMINI_API_KEY"):
                tasks.append(("gemini", lambda: self._search_gemini(query)))
        if self.scope in ("all", "academic"):
            tasks.append(("openalex", lambda: self._search_openalex(query)))
            tasks.append(("semantic_scholar", lambda: self._search_semantic_scholar(query)))
            tasks.append(("arxiv", lambda: self._search_arxiv(query)))
            tasks.append(("crossref", lambda: self._search_crossref(query)))
        if self.scope in ("all", "archives", "academic", "web"):
            tasks.append(("archive", lambda: self._search_archive_org(query)))
            tasks.append(("wayback", lambda: self._search_wayback_cdx(query)))

        collected: List[SearchResult] = []
        if tasks:
            with ThreadPoolExecutor(max_workers=min(len(tasks), 6)) as executor:
                futs = {executor.submit(fn): name for name, fn in tasks}
                for fut in as_completed(futs):
                    name = futs[fut]
                    try:
                        items = fut.result() or []
                        collected.extend(items)
                    except Exception as e:
                        logger.warning(f"Search channel '{name}' failed for '{query}': {e}")

        # Deduplicate by URL while preserving channel diversity
        seen_urls: set[str] = set()
        unique_results: List[SearchResult] = []
        for res in collected:
            key = res.url.strip().rstrip("/")
            if not key or key in seen_urls:
                continue
            seen_urls.add(key)
            res.position = len(unique_results) + 1
            unique_results.append(res)
            if len(unique_results) >= num_results:
                break

        landscape = SearchLandscape(
            query=query,
            results=unique_results,
            related_queries=[],
            questions=[],
        )
        if unique_results:
            with _CACHE_LOCK:
                if len(_SEARCH_CACHE) >= _CACHE_MAX_ENTRIES:
                    oldest_key = min(_SEARCH_CACHE, key=lambda k: _SEARCH_CACHE[k][0])
                    _SEARCH_CACHE.pop(oldest_key, None)
                _SEARCH_CACHE[cache_key] = (time.monotonic(), landscape.model_copy(deep=True))
        return landscape

    def _search_wikipedia(self, query: str) -> List[SearchResult]:
        resp = self._http_get(
            "https://en.wikipedia.org/w/api.php",
            params={
                "action": "query",
                "list": "search",
                "srsearch": query,
                "format": "json",
                "srlimit": 3,
            },
            headers={"User-Agent": _USER_AGENT},
            timeout=self.timeout,
        )
        if resp.status_code != 200:
            return []
        items = resp.json().get("query", {}).get("search", [])
        results: List[SearchResult] = []
        for item in items:
            title = item.get("title", "")
            snippet = re.sub(r"<[^>]+>", "", html.unescape(item.get("snippet", "")))
            slug = urllib.parse.quote(title.replace(" ", "_"))
            url = f"https://en.wikipedia.org/wiki/{slug}"
            results.append(SearchResult(
                title=f"{title} — Wikipedia",
                url=url,
                domain="en.wikipedia.org",
                snippet=snippet,
            ))
        return results

    def _search_duckduckgo(self, query: str) -> List[SearchResult]:
        resp = self._http_get(
            "https://html.duckduckgo.com/html/",
            params={"q": query},
            headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"},
            timeout=self.timeout,
        )
        if resp.status_code != 200:
            return []
        body = resp.text
        links = re.findall(
            r'<a[^>]*class="result__a"[^>]*href="([^"]+)"[^>]*>(.*?)</a>',
            body,
            flags=re.IGNORECASE | re.DOTALL,
        )
        snippets = re.findall(
            r'<a[^>]*class="result__snippet"[^>]*>(.*?)</a>',
            body,
            flags=re.IGNORECASE | re.DOTALL,
        )
        results: List[SearchResult] = []
        for idx, (raw_href, raw_title) in enumerate(links[:8]):
            url = html.unescape(raw_href)
            if "uddg=" in url:
                parsed = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
                if parsed.get("uddg"):
                    url = parsed["uddg"][0]
            if not url.startswith(("http://", "https://")):
                continue
            title = re.sub(r"<[^>]+>", "", html.unescape(raw_title)).strip()
            snip = re.sub(r"<[^>]+>", "", html.unescape(snippets[idx])).strip() if idx < len(snippets) else ""
            if len(snip) < 160 and len(results) < 3 and requests.get is _REAL_REQUESTS_GET:
                excerpt = self._fetch_page_excerpt(url)
                if excerpt:
                    snip = f"{snip} — {excerpt}".strip(" —") if snip else excerpt
            domain = urllib.parse.urlparse(url).netloc
            results.append(SearchResult(
                title=title or domain,
                url=url,
                domain=domain,
                snippet=snip or title,
            ))
        return results

    def _fetch_page_excerpt(self, url: str, max_chars: int = 550) -> str:
        """Fetches a lightweight clean text excerpt from a live web page for deeper grounding."""
        lower = url.lower()
        if lower.endswith((".pdf", ".png", ".jpg", ".jpeg", ".gif", ".zip", ".mp4")):
            return ""
        try:
            resp = self._http_get(
                url,
                headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"},
                timeout=2.5,
            )
            if resp.status_code != 200 or "html" not in (resp.headers.get("Content-Type", "") or "").lower():
                return ""
            raw = resp.text[:40000]
            cleaned = re.sub(r"<(script|style|noscript)[^>]*>.*?</\1>", " ", raw, flags=re.I | re.S)
            cleaned = re.sub(r"<[^>]+>", " ", cleaned)
            cleaned = re.sub(r"\s+", " ", html.unescape(cleaned)).strip()
            return cleaned[:max_chars]
        except Exception:
            return ""

    def _search_gemini(self, query: str) -> List[SearchResult]:
        try:
            g_prov = GeminiSearchProvider()
            landscape = g_prov.search(query, num_results=5)
            return landscape.results
        except Exception:
            return []

    def _search_openalex(self, query: str) -> List[SearchResult]:
        resp = self._http_get(
            "https://api.openalex.org/works",
            params={"search": query, "per-page": 4},
            headers={"User-Agent": _USER_AGENT},
            timeout=self.timeout,
        )
        if resp.status_code != 200:
            return []
        works = resp.json().get("results") or []
        results: List[SearchResult] = []
        for w in works:
            title = (w.get("title") or "").strip()
            doi = w.get("doi") or ""
            loc = (w.get("primary_location") or {}).get("landing_page_url") or ""
            url = doi or loc
            if not url or not title:
                continue
            year = w.get("publication_year") or ""
            cited = w.get("cited_by_count") or 0
            domain = urllib.parse.urlparse(url).netloc or "openalex.org"
            results.append(SearchResult(
                title=f"{title} ({year})",
                url=url,
                domain=domain,
                snippet=f"Peer-reviewed / scholarly work ({year}, cited {cited}x) via OpenAlex.",
            ))
        return results

    def _search_arxiv(self, query: str) -> List[SearchResult]:
        resp = self._http_get(
            "http://export.arxiv.org/api/query",
            params={"search_query": f"all:{query}", "start": 0, "max_results": 4},
            headers={"User-Agent": _USER_AGENT},
            timeout=self.timeout,
        )
        if resp.status_code != 200:
            return []
        root = ET.fromstring(resp.text)
        ns = {"atom": "http://www.w3.org/2005/Atom"}
        results: List[SearchResult] = []
        for entry in root.findall("atom:entry", ns):
            title_el = entry.find("atom:title", ns)
            id_el = entry.find("atom:id", ns)
            sum_el = entry.find("atom:summary", ns)
            if title_el is None or id_el is None:
                continue
            title = re.sub(r"\s+", " ", (title_el.text or "")).strip()
            url = (id_el.text or "").strip()
            summary = re.sub(r"\s+", " ", (sum_el.text or "")).strip() if sum_el is not None else ""
            if url and title:
                results.append(SearchResult(
                    title=title,
                    url=url,
                    domain="arxiv.org",
                    snippet=summary[:280],
                ))
        return results

    def _search_archive_org(self, query: str) -> List[SearchResult]:
        resp = self._http_get(
            "https://archive.org/advancedsearch.php",
            params={
                "q": query,
                "fl[]": ["identifier", "title", "description", "year"],
                "rows": 4,
                "output": "json",
            },
            headers={"User-Agent": _USER_AGENT},
            timeout=self.timeout,
        )
        if resp.status_code != 200:
            return []
        docs = resp.json().get("response", {}).get("docs", [])
        results: List[SearchResult] = []
        for doc in docs:
            ident = doc.get("identifier")
            title = doc.get("title") or ident
            if not ident:
                continue
            desc = doc.get("description") or ""
            if isinstance(desc, list):
                desc = " ".join(str(x) for x in desc)
            year = doc.get("year") or ""
            url = f"https://archive.org/details/{ident}"
            results.append(SearchResult(
                title=f"{title} ({year})" if year else str(title),
                url=url,
                domain="archive.org",
                snippet=re.sub(r"<[^>]+>", "", str(desc))[:260] or "Archived document on Internet Archive.",
            ))
        return results

    def _search_wayback_cdx(self, query: str) -> List[SearchResult]:
        """Queries Wayback Machine CDX API for historical/archived snapshots of old sites."""
        tokens = [t for t in re.findall(r"[a-zA-Z0-9.-]+", query) if len(t) > 2]
        if not tokens:
            return []
        domain_like = next((t for t in tokens if "." in t and not t.endswith(".")), None)
        pattern = f"{domain_like}/*" if domain_like else f"*{tokens[0]}*"
        resp = self._http_get(
            "https://web.archive.org/cdx/search/cdx",
            params={
                "url": pattern,
                "output": "json",
                "limit": 4,
                "filter": "statuscode:200",
                "collapse": "urlkey",
            },
            headers={"User-Agent": _USER_AGENT},
            timeout=self.timeout,
        )
        if resp.status_code != 200:
            return []
        rows = resp.json()
        if not isinstance(rows, list) or len(rows) < 2:
            return []
        results: List[SearchResult] = []
        for row in rows[1:]:
            if not isinstance(row, list) or len(row) < 3:
                continue
            ts, orig = str(row[1]), str(row[2])
            if not orig.startswith(("http://", "https://")):
                continue
            year = ts[:4] if len(ts) >= 4 else "archived"
            wb_url = f"https://web.archive.org/web/{ts}/{orig}"
            orig_domain = urllib.parse.urlparse(orig).netloc or "web.archive.org"
            results.append(SearchResult(
                title=f"[Wayback {year}] {orig_domain}",
                url=wb_url,
                domain="web.archive.org",
                snippet=f"Historical snapshot ({year}) of {orig} preserved in the Wayback Machine.",
            ))
        return results

    def _search_semantic_scholar(self, query: str) -> List[SearchResult]:
        """Queries Semantic Scholar Graph API for peer-reviewed papers and abstracts."""
        resp = self._http_get(
            "https://api.semanticscholar.org/graph/v1/paper/search",
            params={
                "query": query,
                "limit": 4,
                "fields": "title,year,abstract,url,citationCount",
            },
            headers={"User-Agent": _USER_AGENT},
            timeout=self.timeout,
        )
        if resp.status_code != 200:
            return []
        papers = resp.json().get("data") or []
        results: List[SearchResult] = []
        for p in papers:
            title = (p.get("title") or "").strip()
            url = (p.get("url") or "").strip()
            if not title or not url:
                continue
            year = p.get("year") or ""
            cites = p.get("citationCount") or 0
            abstract = (p.get("abstract") or "").strip()
            snippet = (
                f"({year}, {cites} citations) {abstract[:220]}"
                if abstract
                else f"Peer-reviewed paper ({year}, {cites} citations) via Semantic Scholar."
            )
            results.append(SearchResult(
                title=f"{title} ({year})" if year else title,
                url=url,
                domain="www.semanticscholar.org",
                snippet=snippet,
            ))
        return results

    def _search_crossref(self, query: str) -> List[SearchResult]:
        """Queries Crossref REST API for peer-reviewed academic publications and DOIs."""
        resp = self._http_get(
            "https://api.crossref.org/works",
            params={"query": query, "rows": 4, "select": "DOI,title,author,published-print,published-online,abstract"},
            headers={"User-Agent": _USER_AGENT},
            timeout=self.timeout,
        )
        if resp.status_code != 200:
            return []
        items = resp.json().get("message", {}).get("items", [])
        results: List[SearchResult] = []
        for item in items:
            titles = item.get("title") or []
            title = (titles[0] if titles else "").strip()
            doi = (item.get("DOI") or "").strip()
            if not title or not doi:
                continue
            url = f"https://doi.org/{doi}"
            authors = item.get("author") or []
            author_str = ", ".join(
                f"{a.get('family', '')}".strip() for a in authors[:3] if a.get("family")
            )
            pub = item.get("published-print") or item.get("published-online") or {}
            parts = (pub.get("date-parts") or [[]])[0]
            year = str(parts[0]) if parts else ""
            raw_abs = re.sub(r"<[^>]+>", "", item.get("abstract") or "").strip()
            meta_prefix = f"{author_str} ({year}) — " if author_str and year else ""
            snippet = (meta_prefix + (raw_abs[:220] if raw_abs else f"Peer-reviewed DOI: {doi}")).strip()
            results.append(SearchResult(
                title=title,
                url=url,
                domain="doi.org",
                snippet=snippet,
            ))
        return results
