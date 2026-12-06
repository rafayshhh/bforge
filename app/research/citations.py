"""Academic and editorial citation formatter (Standard, APA, MLA, IEEE)."""

import re
import urllib.parse
from datetime import datetime
from typing import List, Union
from app.research.models import VerifiedSource


VALID_CITATION_STYLES = ("Standard", "APA", "MLA", "IEEE", "BibTeX")


def _parse_source_fields(source: Union[VerifiedSource, str]) -> tuple[str, str, str, str]:
    """Extracts (title, domain, url, year) from a VerifiedSource or raw string/URL."""
    year = str(datetime.now().year)
    if isinstance(source, VerifiedSource):
        title = (source.title or source.domain or "Untitled Source").strip()
        url = (source.canonical_url or source.url or "").strip()
        domain = (source.domain or urllib.parse.urlparse(url).netloc or "Web").strip()
        if source.published_date and len(source.published_date) >= 4:
            year = source.published_date[:4]
        return title, domain, url, year

    raw = str(source).strip()
    if raw.startswith(("http://", "https://")):
        parsed = urllib.parse.urlparse(raw)
        domain = parsed.netloc or "Web"
        path_tail = parsed.path.strip("/").split("/")[-1] if parsed.path.strip("/") else domain
        title = path_tail.replace("-", " ").replace("_", " ").title()
        return title, domain, raw, year

    return raw, "Reference", "", year


def format_citation(source: Union[VerifiedSource, str], style: str = "Standard", index: int = 1) -> str:
    """Formats a single source in Standard, APA, MLA, or IEEE style."""
    chosen = style.strip().upper() if style else "STANDARD"
    title, domain, url, year = _parse_source_fields(source)

    if chosen == "APA":
        url_part = f" {url}" if url else ""
        return f"{domain}. ({year}). *{title}*.{url_part}".strip()

    if chosen == "MLA":
        url_part = f", {url}" if url else ""
        return f'"{title}." *{domain}*, {year}{url_part}.'.strip()

    if chosen == "IEEE":
        url_part = f" Available: {url}" if url else ""
        return f'[{index}] {domain}, "{title}," {year}.{url_part}'.strip()

    if chosen == "BIBTEX":
        slug = re.sub(r"[^a-z0-9]+", "", domain.lower().split(".")[0]) or "source"
        key = f"{slug}{year}_{index}"
        url_line = f",\n  url = {{{url}}}" if url else ""
        return (
            f"@misc{{{key},\n"
            f"  author = {{{domain}}},\n"
            f"  title = {{{title}}},\n"
            f"  year = {{{year}}}{url_line}\n"
            f"}}"
        )

    # Standard clean link/label
    if url:
        return f"[{title}]({url}) ({domain})"
    return title


def format_bibliography(sources: List[Union[VerifiedSource, str]], style: str = "Standard") -> List[str]:
    """Formats a list of sources into a styled bibliography."""
    return [format_citation(src, style=style, index=idx) for idx, src in enumerate(sources, 1)]
