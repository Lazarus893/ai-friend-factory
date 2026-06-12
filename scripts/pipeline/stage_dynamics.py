"""Stage 4 — dynamics (text only in this build).

Image / video / share sub-stages are surfaced here as task hints but
the orchestrator's serial demo focuses on the text track. Generators
are still callable directly via gen_image / gen_share / etc. when the
agent decides to produce those modalities.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import yaml

from .base import Stage, StageContext, StageResult, STAGE_DONE


class DynamicsTextStage(Stage):
    name = "dynamics-text"

    def run(self, ctx: StageContext) -> StageResult:
        spec = ctx.spec
        dyn = spec.setdefault("dynamics", {})

        # Inject topic seeds from archetype banks (deterministic).
        if not dyn.get("topic_seeds") and ctx.moments_seeds_path.is_file():
            try:
                banks = yaml.safe_load(ctx.moments_seeds_path.read_text(encoding="utf-8")) or {}
            except yaml.YAMLError:
                banks = {}
            arche = spec.get("archetype")
            if arche and arche in banks and isinstance(banks[arche], list):
                dyn["topic_seeds"] = list(banks[arche])

        if not dyn.get("post_cadence_per_week"):
            # Fall back to archetype default if any.
            arche = spec.get("archetype")
            arch_path = ctx.archetypes_dir / f"{arche}.json" if arche else None
            if arch_path and arch_path.is_file():
                arch = json.loads(arch_path.read_text(encoding="utf-8"))
                cadence = (arch.get("dynamics") or {}).get("post_cadence_per_week")
                if cadence:
                    dyn["post_cadence_per_week"] = cadence

        # Need agent: write recent_posts (text variants) + tone_drift_rules.
        need_agent = not dyn.get("recent_posts")

        if need_agent:
            task_frontmatter = {
                "friend_id": ctx.friend_id,
                "stage": "dynamics-text",
                "schema_keys_to_fill": [
                    "dynamics.recent_posts (3–5 text posts)",
                    "dynamics.tone_drift_rules (optional, free text)",
                ],
                "template_to_render": "templates/layers/L4_dynamics.md.tmpl",
                "out_path": str(self.out_md_path(ctx).relative_to(ctx.friend_dir.parent)),
            }
            body = _dynamics_task_body(spec)

            def validator(fm: dict[str, Any]) -> list[str]:
                errs: list[str] = []
                patch = fm.get("schema_patch") or {}
                d = (patch.get("dynamics") or {}) if isinstance(patch, dict) else {}
                posts = d.get("recent_posts") or dyn.get("recent_posts") or []
                if not isinstance(posts, list) or len(posts) < 1:
                    errs.append("dynamics.recent_posts must contain ≥1 entry")
                else:
                    for i, p in enumerate(posts):
                        if not isinstance(p, dict):
                            errs.append(f"recent_posts[{i}] must be an object")
                            continue
                        kind = p.get("kind")
                        if kind not in {"text", "image", "video", "share_xhs", "share_bili"}:
                            errs.append(
                                f"recent_posts[{i}].kind invalid: {kind!r}"
                            )
                        if kind == "text" and not p.get("text"):
                            errs.append(f"recent_posts[{i}].text missing for kind=text")
                return errs

            return self.gate_on_out_md(
                ctx,
                task_frontmatter=task_frontmatter,
                task_body=body,
                validator=validator,
            )

        return StageResult(status=STAGE_DONE)


def _dynamics_task_body(spec: dict[str, Any]) -> str:
    seeds = (spec.get("dynamics") or {}).get("topic_seeds") or []
    return f"""# Stage: dynamics-text — 写朋友圈（PRD D 组）

## Friend so far
```json
{json.dumps(spec, ensure_ascii=False, indent=2)}
```

## 你要做的

1. 从下面 topic_seeds 里挑 3–5 条，**写成 ta 自己的朋友圈文案**：
   - kind="text" 的纯文字 post 至少 3 条
   - 可以混 1 条 kind="image"（占位 media_path）或 share 类型
   - 每条 ≤80 字，**第一人称**，**当下**视角
   - 时间戳给最近 14 天内的 ISO 8601

2. （可选）写 `dynamics.tone_drift_rules` 一句话：例 "深夜更柔，白天偏冷静"

## topic_seeds 池（按 archetype 已注入）
{chr(10).join("- " + s for s in seeds) if seeds else "（空 — 自由发挥）"}

## 输出格式

```markdown
---
schema_patch:
  dynamics:
    tone_drift_rules: "..."
    recent_posts:
      - kind: text
        text: "..."
        posted_at: "2026-06-05T22:14:00+08:00"
      - kind: text
        text: "..."
        posted_at: "2026-06-08T09:02:00+08:00"
      - kind: image
        text: "..."
        media_path: "moments/post-img-001.png"
        posted_at: "2026-06-10T18:30:00+08:00"
rendered_layer: L4
---

# L4 (rendered)
<填好的 L4 模板正文>
```

## 反 slop 守则
- ✗ "最近在思考效率与生活的平衡 ✨"
- ✗ "分享一个小确幸：今天的咖啡很好喝 ☕"
- ✓ "便利店的关东煮汤比上周咸，可能换了人。"
- ✓ "邻居那只橘猫今天又坐我阳台了，蹲了 12 分钟。"
"""
