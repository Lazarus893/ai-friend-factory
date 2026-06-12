"""Skills generator — wraps `npx skills find <query> --json`."""
from __future__ import annotations

import json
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


def _mock_skills(query: str) -> list[dict[str, Any]]:
    return [
        {
            "name": f"mock-skill-for-{query}",
            "description": f"[MOCK] candidate skill for query '{query}'",
            "source": "mock",
        }
    ]


class SkillsGenerator(Generator):
    name = "skills"

    def build(
        self,
        spec: dict[str, Any],
        task_md_path: Path,
        *,
        query: str = "",
        out_path: Path | None = None,
    ) -> ContentArtifact:
        if not query:
            raise GeneratorError("SkillsGenerator: `query` required")
        if out_path is None:
            raise GeneratorError("SkillsGenerator: `out_path` required")
        out_path = Path(out_path)
        out_path.parent.mkdir(parents=True, exist_ok=True)

        npx = which("npx")
        used_mock = False
        items: list[dict[str, Any]] | None = None

        if npx is None:
            warn("npx not found in PATH; mocking find-skills")
            used_mock = True
        else:
            argv = [npx, "skills", "find", query, "--json"]
            info(f"calling find-skills: {query}")
            result = run_subprocess(argv, timeout=60.0)
            if result.returncode != 0 or not result.stdout.strip():
                warn(
                    "find-skills (npx skills find) not available; mocking. "
                    f"stderr={result.stderr[:160]}"
                )
                used_mock = True
            else:
                try:
                    parsed = json.loads(result.stdout)
                    if isinstance(parsed, dict):
                        for k in ("skills", "items", "results", "data"):
                            if k in parsed and isinstance(parsed[k], list):
                                parsed = parsed[k]
                                break
                    if isinstance(parsed, list):
                        items = parsed
                    else:
                        used_mock = True
                except json.JSONDecodeError:
                    warn("find-skills output not JSON; mocking")
                    used_mock = True

        if used_mock:
            items = _mock_skills(query)

        out_path.write_text(
            json.dumps(items or [], ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return ContentArtifact(
            kind="skills",
            path=out_path,
            meta={"mock": used_mock, "query": query, "count": len(items or [])},
        )
