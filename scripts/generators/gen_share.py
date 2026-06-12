"""Share generator — opencli xhs / bili adapter.

Tries `opencli xiaohongshu hot --topic <seed> --limit 3 -f json` /
`opencli bilibili trending -f json`. If unavailable, writes a mock
share.json with one sample entry so downstream still validates.
"""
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


def _mock_xhs(topic: str) -> list[dict[str, Any]]:
    return [
        {
            "url": "https://www.xiaohongshu.com/explore/MOCK_001",
            "title": f"[MOCK] 关于 {topic} 的一篇帖子",
            "cover": "https://example.com/mock_cover.jpg",
            "author": "mock_user",
            "platform": "xhs",
        }
    ]


def _mock_bili(topic: str) -> list[dict[str, Any]]:
    return [
        {
            "url": "https://www.bilibili.com/video/MOCKBV0001",
            "title": f"[MOCK] 关于 {topic} 的视频",
            "cover": "https://example.com/mock_bili_cover.jpg",
            "author": "mock_uploader",
            "platform": "bili",
        }
    ]


class ShareGenerator(Generator):
    name = "share"

    def build(
        self,
        spec: dict[str, Any],
        task_md_path: Path,
        *,
        platform: str = "xhs",
        topic: str = "生活",
        limit: int = 3,
        out_path: Path | None = None,
    ) -> ContentArtifact:
        if out_path is None:
            raise GeneratorError("ShareGenerator: `out_path` required")
        out_path = Path(out_path)
        out_path.parent.mkdir(parents=True, exist_ok=True)

        opencli = which("opencli")
        used_mock = False
        items: list[dict[str, Any]] | None = None

        if opencli is None:
            warn("opencli not found in PATH; using mock share data")
            used_mock = True
        else:
            if platform == "xhs":
                argv = [
                    opencli,
                    "xiaohongshu",
                    "hot",
                    "--topic",
                    topic,
                    "--limit",
                    str(limit),
                    "-f",
                    "json",
                ]
            elif platform == "bili":
                argv = [
                    opencli,
                    "bilibili",
                    "trending",
                    "-f",
                    "json",
                ]
            else:
                raise GeneratorError(f"unknown platform: {platform}")
            info(f"calling opencli {platform} ({topic})")
            result = run_subprocess(argv, timeout=60.0)
            if result.returncode != 0 or not result.stdout.strip():
                warn(
                    f"opencli {platform} sub-command missing or failed; "
                    f"using mock data. stderr={result.stderr[:160]}"
                )
                used_mock = True
            else:
                try:
                    parsed = json.loads(result.stdout)
                except json.JSONDecodeError:
                    warn("opencli output not JSON; using mock")
                    used_mock = True
                    parsed = None
                if parsed is not None:
                    items = self._normalize(parsed, platform)

        if used_mock:
            items = _mock_xhs(topic) if platform == "xhs" else _mock_bili(topic)

        out_path.write_text(
            json.dumps(items or [], ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return ContentArtifact(
            kind="share",
            path=out_path,
            meta={"mock": used_mock, "platform": platform, "topic": topic, "count": len(items or [])},
        )

    @staticmethod
    def _normalize(raw: Any, platform: str) -> list[dict[str, Any]]:
        # Accept both raw list and {data:[...]} envelopes.
        if isinstance(raw, dict):
            for key in ("data", "items", "results"):
                if key in raw and isinstance(raw[key], list):
                    raw = raw[key]
                    break
        if not isinstance(raw, list):
            return []
        out: list[dict[str, Any]] = []
        for it in raw:
            if not isinstance(it, dict):
                continue
            out.append(
                {
                    "url": it.get("url") or it.get("link") or "",
                    "title": it.get("title") or it.get("desc") or "",
                    "cover": it.get("cover") or it.get("thumbnail") or "",
                    "author": it.get("author") or it.get("uploader") or "",
                    "platform": platform,
                }
            )
        return out
