"""Layer renderer.

Reads `templates/layers/*.md.tmpl` files. Each template has a YAML
frontmatter declaring:

    layer: L0..L6
    requires: [keys ...]   # missing => RenderError
    optional: [keys ...]   # missing => skipped block
    after:   [layer ids]   # topo dependency

Renders with Jinja2 (StrictUndefined for required keys; lenient via
`default()` filter for optional keys already in templates).

This module is **deterministic**: it does not call any LLM and does
not invent placeholder content. Missing required keys raise.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml
from jinja2 import Environment, StrictUndefined, Undefined


class RenderError(ValueError):
    """Raised when a template cannot render (missing required key, etc.)."""


_FRONTMATTER_RE = re.compile(r"^---\s*\n(.*?)\n---\s*\n(.*)$", re.DOTALL)


@dataclass
class Layer:
    layer_id: str
    path: Path
    frontmatter: dict[str, Any]
    body: str

    @property
    def requires(self) -> list[str]:
        return list(self.frontmatter.get("requires") or [])

    @property
    def optional(self) -> list[str]:
        return list(self.frontmatter.get("optional") or [])

    @property
    def after(self) -> list[str]:
        return list(self.frontmatter.get("after") or [])


def _parse_template(path: Path) -> Layer:
    text = path.read_text(encoding="utf-8")
    m = _FRONTMATTER_RE.match(text)
    if not m:
        raise RenderError(f"{path}: missing YAML frontmatter")
    fm = yaml.safe_load(m.group(1)) or {}
    body = m.group(2)
    layer_id = fm.get("layer")
    if not layer_id:
        raise RenderError(f"{path}: frontmatter must include `layer:`")
    return Layer(layer_id=layer_id, path=path, frontmatter=fm, body=body)


def _topo_sort(layers: list[Layer]) -> list[Layer]:
    by_id = {layer.layer_id: layer for layer in layers}
    visited: dict[str, int] = {}  # 0=visiting,1=done
    order: list[Layer] = []

    def visit(node: Layer) -> None:
        state = visited.get(node.layer_id, -1)
        if state == 1:
            return
        if state == 0:
            raise RenderError(f"cycle detected at {node.layer_id}")
        visited[node.layer_id] = 0
        for dep_id in node.after:
            dep = by_id.get(dep_id)
            if dep is None:
                # Dep not present (e.g. user removed L3) → skip silently;
                # this is intentional: layers are pluggable.
                continue
            visit(dep)
        visited[node.layer_id] = 1
        order.append(node)

    for layer in layers:
        visit(layer)
    return order


class _LenientUndefined(Undefined):
    """Render to empty when truly missing — used only for `optional` keys.

    We render templates twice: once strict to verify `requires`, then
    lenient for the actual output so missing optional keys don't blow up
    `{% if foo %}` blocks.
    """

    def __str__(self) -> str:
        return ""

    def __bool__(self) -> bool:
        return False

    def __iter__(self):  # noqa: D401
        return iter([])


class LayerRenderer:
    """Renders all layers under a directory of `*.md.tmpl` files."""

    def __init__(self, templates_dir: Path):
        self.templates_dir = Path(templates_dir)
        if not self.templates_dir.is_dir():
            raise RenderError(f"templates_dir not found: {templates_dir}")
        self._layers: list[Layer] | None = None

    def layers(self) -> list[Layer]:
        if self._layers is None:
            files = sorted(self.templates_dir.glob("*.md.tmpl"))
            self._layers = [_parse_template(p) for p in files]
        return self._layers

    def ordered_layers(self) -> list[Layer]:
        return _topo_sort(self.layers())

    @staticmethod
    def _flatten(spec: dict[str, Any]) -> dict[str, Any]:
        """Templates use bare keys (`name`, `signature`, `soul_md`...).
        Flatten the nested FriendSpec into the union of top-level + nested
        sub-objects so templates can reference any field directly.
        """
        out: dict[str, Any] = {}
        for k, v in spec.items():
            if isinstance(v, dict):
                # Merge nested keys; later top-level keys win.
                for sk, sv in v.items():
                    out.setdefault(sk, sv)
            out[k] = v
        # Provide first_person_voice default
        out.setdefault("first_person_voice", "我")
        return out

    def render_layer(self, layer: Layer, spec: dict[str, Any]) -> str:
        """Render a single layer. Raises RenderError if `requires` missing."""
        ctx = self._flatten(spec)
        # Verify requires.
        for key in layer.requires:
            if ctx.get(key) in (None, "", []):
                raise RenderError(
                    f"{layer.layer_id}: required key `{key}` missing/empty"
                )
        env = Environment(
            undefined=_LenientUndefined,
            autoescape=False,
            trim_blocks=False,
            lstrip_blocks=False,
        )
        try:
            template = env.from_string(layer.body)
            return template.render(**ctx)
        except Exception as exc:  # noqa: BLE001
            raise RenderError(f"{layer.layer_id}: render failed: {exc}") from exc

    def render_all(
        self,
        spec: dict[str, Any],
        out_dir: Path,
        *,
        skip_missing_requires: bool = True,
    ) -> tuple[list[str], dict[str, str]]:
        """Render every layer in topo order. Writes per-layer files into
        `out_dir / layers / <layer_id>.md`. Returns (layer_ids, rendered_map).

        If `skip_missing_requires` is True, a layer whose required keys
        are not yet filled is silently skipped (used during partial /
        progressive rendering between stages). Set False when producing
        the final `system_prompt.md` to enforce completeness.
        """
        out_dir = Path(out_dir)
        layers_dir = out_dir / "layers"
        layers_dir.mkdir(parents=True, exist_ok=True)

        rendered: dict[str, str] = {}
        ordered_ids: list[str] = []
        for layer in self.ordered_layers():
            try:
                text = self.render_layer(layer, spec)
            except RenderError:
                if skip_missing_requires:
                    continue
                raise
            (layers_dir / f"{layer.layer_id}.md").write_text(text, encoding="utf-8")
            rendered[layer.layer_id] = text
            ordered_ids.append(layer.layer_id)
        return ordered_ids, rendered

    def assemble_system_prompt(
        self, rendered: dict[str, str], ordered_ids: list[str]
    ) -> str:
        parts = []
        for lid in ordered_ids:
            text = rendered.get(lid, "").strip()
            if text:
                parts.append(text)
        return "\n\n".join(parts) + "\n"
