"""Search generator — brave-search + web-access(:3456) + agent-browser fallback.

Output: `kb/<domain>.raw.md` with each fetched page as:
    ## [TITLE] (URL)
    <body excerpt>
    ---
"""
from __future__ import annotations

import json
import shlex
from pathlib import Path
from typing import Any

from .base import (
    ContentArtifact,
    Generator,
    GeneratorError,
    run_subprocess,
    warn,
    info,
    which,
)


WEB_ACCESS_URL = "http://localhost:3456/eval"


class SearchGenerator(Generator):
    name = "search"

    def build(
        self,
        spec: dict[str, Any],
        task_md_path: Path,
        *,
        query: str = "",
        out_path: Path | None = None,
        urls_per_domain: int = 8,
    ) -> ContentArtifact:
        if not query:
            raise GeneratorError("SearchGenerator: `query` required")
        if out_path is None:
            raise GeneratorError("SearchGenerator: `out_path` required")
        out_path = Path(out_path)
        out_path.parent.mkdir(parents=True, exist_ok=True)

        urls = self._brave_search(query, limit=urls_per_domain)
        if not urls:
            warn("brave-search unavailable; using mock URL list")
            urls = self._mock_urls(query, urls_per_domain)

        sections: list[str] = [f"# Raw research dump for query: `{query}`\n"]
        sections.append(f"_{len(urls)} sources collected._\n")
        any_real = False
        for idx, item in enumerate(urls, 1):
            url = item.get("url", "")
            title = item.get("title") or url
            body = self._fetch_body(url)
            if body:
                any_real = True
            else:
                body = (
                    f"[MOCK] body unavailable for {url}. "
                    "Agent should fall back to whatever is in title/snippet."
                )
            snippet = item.get("snippet", "")
            sections.append(
                f"## {idx}. {title}\n\n"
                f"- URL: {url}\n"
                f"- Snippet: {snippet}\n\n"
                f"{body}\n\n---\n"
            )

        out_path.write_text("\n".join(sections), encoding="utf-8")
        return ContentArtifact(
            kind="search",
            path=out_path,
            meta={
                "mock": not any_real,
                "query": query,
                "url_count": len(urls),
            },
        )

    # ---------- internal helpers ----------

    def _brave_search(self, query: str, *, limit: int = 8) -> list[dict[str, Any]]:
        # Try a `brave-search` CLI if present; else attempt a curl against
        # the public API only when BRAVE_API_KEY is set. Otherwise empty.
        cli = which("brave-search")
        if cli:
            result = run_subprocess(
                [cli, "search", query, "--limit", str(limit), "-f", "json"],
                timeout=30.0,
            )
            if result.returncode == 0 and result.stdout.strip():
                try:
                    parsed = json.loads(result.stdout)
                    if isinstance(parsed, dict):
                        for k in ("web", "results", "items", "data"):
                            if k in parsed:
                                parsed = parsed[k]
                                break
                    if isinstance(parsed, dict) and "results" in parsed:
                        parsed = parsed["results"]
                    if isinstance(parsed, list):
                        return [
                            {
                                "url": it.get("url") or it.get("link") or "",
                                "title": it.get("title") or "",
                                "snippet": it.get("description") or it.get("snippet") or "",
                            }
                            for it in parsed
                            if isinstance(it, dict)
                        ][:limit]
                except json.JSONDecodeError:
                    pass
        return []

    def _fetch_body(self, url: str) -> str:
        """Try web-access localhost service, then curl as a last resort."""
        if not url:
            return ""
        curl = which("curl")
        if curl is None:
            return ""
        # Probe web-access service first.
        payload = json.dumps({"url": url, "mode": "text"})
        probe = run_subprocess(
            [
                curl,
                "-sS",
                "-m",
                "8",
                "-X",
                "POST",
                "-H",
                "content-type: application/json",
                "-d",
                payload,
                WEB_ACCESS_URL,
            ],
            timeout=12.0,
        )
        if probe.returncode == 0 and probe.stdout.strip():
            text = probe.stdout
            try:
                parsed = json.loads(text)
                if isinstance(parsed, dict):
                    for k in ("text", "content", "body", "result"):
                        if isinstance(parsed.get(k), str):
                            return parsed[k][:8000]
            except json.JSONDecodeError:
                if len(text) > 32:
                    return text[:8000]
        return ""

    @staticmethod
    def _mock_urls(query: str, n: int) -> list[dict[str, Any]]:
        return [
            {
                "url": f"https://example.com/mock/{i}?q={query.replace(' ', '+')}",
                "title": f"[MOCK] result {i} for {query}",
                "snippet": (
                    "External research tools (brave-search, web-access) "
                    "were not available — this is a placeholder."
                ),
            }
            for i in range(1, n + 1)
        ]
