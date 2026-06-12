"""Generator base class and subprocess helpers."""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


class GeneratorError(RuntimeError):
    pass


@dataclass
class ContentArtifact:
    kind: str  # "image" | "video" | "share" | "skills" | "search"
    path: Path
    meta: dict[str, Any] = field(default_factory=dict)


def warn(msg: str) -> None:
    sys.stdout.write(f"WARN: {msg}\n")
    sys.stdout.flush()


def info(msg: str) -> None:
    sys.stdout.write(f"INFO: {msg}\n")
    sys.stdout.flush()


def which(cmd: str) -> str | None:
    return shutil.which(cmd)


def run_subprocess(
    argv: list[str],
    *,
    cwd: Path | None = None,
    timeout: float = 120.0,
    capture: bool = True,
    env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess:
    """Thin subprocess wrapper. Never raises on non-zero — caller checks."""
    real_env = os.environ.copy()
    if env:
        real_env.update(env)
    return subprocess.run(
        argv,
        cwd=str(cwd) if cwd else None,
        timeout=timeout,
        check=False,
        capture_output=capture,
        text=True,
        env=real_env,
    )


class Generator:
    """Base interface. Subclasses implement `build()`."""

    name: str = "generator"

    def build(self, spec: dict[str, Any], task_md_path: Path) -> ContentArtifact:
        raise NotImplementedError
