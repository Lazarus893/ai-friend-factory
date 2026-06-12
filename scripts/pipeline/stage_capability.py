"""Stage 5 — capability (L5)."""
from __future__ import annotations

import json
from typing import Any

from .base import Stage, StageContext, StageResult, STAGE_DONE


class CapabilityStage(Stage):
    name = "capability"

    def run(self, ctx: StageContext) -> StageResult:
        spec = ctx.spec
        cap = spec.setdefault("capability", {})

        # Capability is *almost* deterministic — we accept whatever the
        # batch / archetype gave us and only ask the agent if everything
        # is empty.
        empty = (
            not cap.get("likes")
            and not cap.get("skills")
            and not cap.get("knowledge_domains")
        )
        if empty:
            task_frontmatter = {
                "friend_id": ctx.friend_id,
                "stage": "capability",
                "schema_keys_to_fill": [
                    "capability.likes (info-retrieval taste)",
                    "capability.skills (declared abilities)",
                    "capability.knowledge_domains (1–3 domain entries)",
                    "capability.retrieval_sources (optional)",
                ],
                "template_to_render": "templates/layers/L5_capability.md.tmpl",
                "out_path": str(self.out_md_path(ctx).relative_to(ctx.friend_dir.parent)),
            }
            body = _capability_task_body(spec)
            return self.gate_on_out_md(
                ctx,
                task_frontmatter=task_frontmatter,
                task_body=body,
            )

        # Optional deterministic enrichment: run find-skills against each
        # declared `skills[]` entry and dump candidates for downstream use.
        skills = cap.get("skills") or []
        if skills:
            from generators.gen_skills import SkillsGenerator

            for sk in skills[:3]:
                out = ctx.friend_dir / "kb" / f"_skills_{_slug(sk)}.json"
                if out.exists():
                    continue
                try:
                    SkillsGenerator().build(spec, self.task_md_path(ctx),
                                            query=str(sk), out_path=out)
                except Exception as exc:  # noqa: BLE001
                    print(f"WARN: find-skills failed for '{sk}': {exc}")

        return StageResult(status=STAGE_DONE)


def _slug(s: str) -> str:
    return "".join(ch if ch.isalnum() else "_" for ch in s)[:32] or "x"


def _capability_task_body(spec: dict[str, Any]) -> str:
    return f"""# Stage: capability — 喜欢 / 擅长 / 指导（PRD F 组 → L5）

## Friend so far
```json
{json.dumps(spec, ensure_ascii=False, indent=2)}
```

## 你要做的

1. **likes (信息检索口味)** — 2–4 条具体方向
2. **skills (擅长)** — 2–4 条**声明性**能力
3. **knowledge_domains** — 1–3 个具体领域，每个带 `seed_query`：
   ```yaml
   - name: "城市散步"
     seed_query: "如何规划一条 3km 的城市散步路线"
     deep_research: true
   ```

## 输出格式

```markdown
---
schema_patch:
  capability:
    likes: ["...", "..."]
    skills: ["...", "..."]
    knowledge_domains:
      - name: "..."
        seed_query: "..."
        deep_research: true
    retrieval_sources: ["web-access", "brave-search", "kb"]
rendered_layer: L5
---

# L5 (rendered)
<填好的 L5 模板正文>
```
"""
