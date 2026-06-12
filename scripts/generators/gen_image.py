"""Image generator → nano-banana-pro CLI.

The agent provides the prompt (in task.md frontmatter or via call args).
We never invent prompts here.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from .base import (
    ContentArtifact,
    Generator,
    GeneratorError,
    run_subprocess,
    warn,
    info,
)

NBP_SCRIPT = Path.home() / ".claude/skills/nano-banana-pro/scripts/generate_image.py"


class ImageGenerator(Generator):
    name = "image"

    def build(
        self,
        spec: dict[str, Any],
        task_md_path: Path,
        *,
        prompt: str | None = None,
        out_path: Path | None = None,
        resolution: str = "1K",
    ) -> ContentArtifact:
        if not prompt:
            raise GeneratorError("ImageGenerator: `prompt` is required")
        if out_path is None:
            raise GeneratorError("ImageGenerator: `out_path` is required")
        out_path = Path(out_path)
        out_path.parent.mkdir(parents=True, exist_ok=True)

        if not NBP_SCRIPT.is_file():
            warn(
                f"nano-banana-pro CLI not found at {NBP_SCRIPT}; "
                "falling back to placeholder image"
            )
            self._write_placeholder(out_path, prompt)
            return ContentArtifact(
                kind="image",
                path=out_path,
                meta={"mock": True, "prompt": prompt},
            )

        argv = [
            "uv",
            "run",
            str(NBP_SCRIPT),
            "--prompt",
            prompt,
            "--filename",
            str(out_path),
            "--resolution",
            resolution,
        ]
        info(f"calling nano-banana-pro → {out_path.name}")
        result = run_subprocess(argv, timeout=180.0)
        if result.returncode != 0 or not out_path.exists():
            warn(
                "nano-banana-pro failed "
                f"(rc={result.returncode}); falling back to placeholder. "
                f"stderr={result.stderr[:200]}"
            )
            self._write_placeholder(out_path, prompt)
            return ContentArtifact(
                kind="image",
                path=out_path,
                meta={"mock": True, "prompt": prompt, "error": result.stderr[:200]},
            )
        return ContentArtifact(
            kind="image",
            path=out_path,
            meta={"prompt": prompt, "resolution": resolution},
        )

    @staticmethod
    def _write_placeholder(out_path: Path, prompt: str) -> None:
        # Write a tiny placeholder PNG (1x1 transparent) plus a sidecar
        # `.prompt.txt` so downstream stages still find a file.
        # Using a hard-coded 1x1 PNG byte string avoids Pillow as a dep.
        png_1x1 = (
            b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08"
            b"\x06\x00\x00\x00\x1f\x15\xc4\x89\x00\x00\x00\rIDATx\x9cc\x00\x01\x00\x00"
            b"\x05\x00\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82"
        )
        if out_path.suffix.lower() == ".png":
            out_path.write_bytes(png_1x1)
        else:
            out_path.write_bytes(png_1x1)
        sidecar = out_path.with_suffix(out_path.suffix + ".prompt.txt")
        sidecar.write_text(prompt, encoding="utf-8")
