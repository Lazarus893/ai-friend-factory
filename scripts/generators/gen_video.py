"""Video generator — validates seedance JSON written by the agent.

Schema (lightweight check):
  {
    "imgs":   [...]  // <= 9
    "vids":   [...]  // <= 3
    "audio":  [...]  // <= 3
    "duration": int  // optional, seconds
    "res":    str    // e.g. "720p"
    "shots":  [...]  // optional
  }
We never call seedance ourselves.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .base import ContentArtifact, Generator, GeneratorError, info


class VideoGenerator(Generator):
    name = "video"

    def build(
        self,
        spec: dict[str, Any],
        task_md_path: Path,
        *,
        seedance_json: dict[str, Any] | None = None,
        out_path: Path | None = None,
    ) -> ContentArtifact:
        if seedance_json is None:
            raise GeneratorError("VideoGenerator: `seedance_json` required")
        if out_path is None:
            raise GeneratorError("VideoGenerator: `out_path` required")
        self._validate(seedance_json)
        out_path = Path(out_path)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(
            json.dumps(seedance_json, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        info(f"seedance prompt written → {out_path.name}")
        return ContentArtifact(
            kind="video",
            path=out_path,
            meta={"validated": True},
        )

    @staticmethod
    def _validate(payload: dict[str, Any]) -> None:
        if not isinstance(payload, dict):
            raise GeneratorError("seedance JSON must be an object")
        for field, limit in (("imgs", 9), ("vids", 3), ("audio", 3)):
            v = payload.get(field, [])
            if v is None:
                continue
            if not isinstance(v, list):
                raise GeneratorError(f"seedance.{field} must be a list")
            if len(v) > limit:
                raise GeneratorError(
                    f"seedance.{field} exceeds limit {limit} (got {len(v)})"
                )
