"""Stage base — context + helpers shared across all stages.

Stages are "thinking checkpoints":
- The orchestrator runs each stage in order.
- Each stage MAY perform deterministic work (render layers, call CLIs).
- When the stage needs creative input, it writes `<stage>.task.md` and
  returns STAGE_PENDING; the agent then writes `<stage>.out.md` with a
  `schema_patch` frontmatter block, and on `--resume` we merge the patch.

No stage calls any LLM.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

import yaml

STAGE_DONE = "done"
STAGE_PENDING = "pending"
STAGE_ERROR = "error"

STAGE_ORDER: list[str] = [
    "identity",
    "persona",
    "relationship",
    "dynamics-text",
    "capability",
    "knowledge",
    "tools",
    "eval",
]

_FRONTMATTER_RE = re.compile(r"^---\s*\n(.*?)\n---\s*\n?(.*)$", re.DOTALL)


def deep_update(target: dict[str, Any], patch: dict[str, Any]) -> dict[str, Any]:
    """Recursive dict merge. Lists are replaced (not extended)."""
    for k, v in (patch or {}).items():
        if (
            k in target
            and isinstance(target[k], dict)
            and isinstance(v, dict)
        ):
            deep_update(target[k], v)
        else:
            target[k] = v
    return target


def parse_out_md(path: Path) -> tuple[dict[str, Any], str]:
    """Returns (frontmatter_dict, body_text). Raises ValueError on bad YAML."""
    text = path.read_text(encoding="utf-8")
    m = _FRONTMATTER_RE.match(text)
    if not m:
        raise ValueError(
            f"{path}: missing YAML frontmatter (expected leading `---`)"
        )
    try:
        fm = yaml.safe_load(m.group(1)) or {}
    except yaml.YAMLError as e:
        raise ValueError(f"{path}: YAML parse error: {e}") from e
    if not isinstance(fm, dict):
        raise ValueError(f"{path}: frontmatter must be a mapping, got {type(fm).__name__}")
    return fm, m.group(2).lstrip()


def write_task_md(
    path: Path,
    *,
    frontmatter: dict[str, Any],
    body: str,
    extra_errors: str | None = None,
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fm_text = yaml.safe_dump(
        frontmatter,
        sort_keys=False,
        allow_unicode=True,
        default_flow_style=False,
    ).strip()
    parts = [f"---\n{fm_text}\n---\n", body]
    if extra_errors:
        parts.append(f"\n\n## Validation errors\n{extra_errors}\n")
    path.write_text("".join(parts), encoding="utf-8")


@dataclass
class StageContext:
    friend_id: str
    friend_dir: Path
    spec: dict[str, Any]
    state: dict[str, Any]
    templates_dir: Path
    archetypes_dir: Path
    moments_seeds_path: Path
    references_dir: Path
    batch_meta: dict[str, Any] = field(default_factory=dict)

    @property
    def staging_dir(self) -> Path:
        d = self.friend_dir / "staging"
        d.mkdir(parents=True, exist_ok=True)
        return d

    @property
    def layers_dir(self) -> Path:
        d = self.friend_dir / "layers"
        d.mkdir(parents=True, exist_ok=True)
        return d

    def write_state(self) -> None:
        path = self.friend_dir / ".state.json"
        path.write_text(
            json.dumps(self.state, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def write_profile(self) -> None:
        path = self.friend_dir / "profile.json"
        path.write_text(
            json.dumps(self.spec, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )


@dataclass
class StageResult:
    status: str  # STAGE_DONE | STAGE_PENDING | STAGE_ERROR
    pending_path: Path | None = None
    message: str = ""


class Stage:
    """Base class — subclasses define `name` + `run()`."""

    name: str = "base"

    def task_md_path(self, ctx: StageContext) -> Path:
        return ctx.staging_dir / f"{self.name}.task.md"

    def out_md_path(self, ctx: StageContext) -> Path:
        return ctx.staging_dir / f"{self.name}.out.md"

    def run(self, ctx: StageContext) -> StageResult:
        raise NotImplementedError

    # Helper used by subclasses: if out.md exists → merge & return DONE.
    # If not exist → write task.md → return PENDING.
    def gate_on_out_md(
        self,
        ctx: StageContext,
        *,
        task_frontmatter: dict[str, Any],
        task_body: str,
        on_merge: Callable[[dict[str, Any], str], None] | None = None,
        validator: Callable[[dict[str, Any]], list[str]] | None = None,
    ) -> StageResult:
        out_path = self.out_md_path(ctx)
        task_path = self.task_md_path(ctx)
        if out_path.exists():
            try:
                fm, body = parse_out_md(out_path)
            except ValueError as e:
                # Write back the error onto task.md so the agent can fix.
                write_task_md(
                    task_path,
                    frontmatter=task_frontmatter,
                    body=task_body,
                    extra_errors=str(e),
                )
                return StageResult(
                    status=STAGE_PENDING,
                    pending_path=task_path,
                    message=f"out.md parse error: {e}",
                )
            errors: list[str] = []
            if validator is not None:
                errors = validator(fm) or []
            if errors:
                write_task_md(
                    task_path,
                    frontmatter=task_frontmatter,
                    body=task_body,
                    extra_errors="\n".join(f"- {e}" for e in errors),
                )
                return StageResult(
                    status=STAGE_PENDING,
                    pending_path=task_path,
                    message=f"validation failed: {errors}",
                )
            patch = fm.get("schema_patch") or {}
            if patch:
                deep_update(ctx.spec, patch)
            if on_merge is not None:
                on_merge(fm, body)
            return StageResult(status=STAGE_DONE)

        # Need agent input.
        write_task_md(
            task_path,
            frontmatter=task_frontmatter,
            body=task_body,
        )
        return StageResult(
            status=STAGE_PENDING,
            pending_path=task_path,
            message=f"task.md written for stage {self.name}",
        )
