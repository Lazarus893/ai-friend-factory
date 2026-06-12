"""Stage 3 — relationship (L3)."""
from __future__ import annotations

import json
from typing import Any

from .base import Stage, StageContext, StageResult, STAGE_DONE

STAGE_VALUES = {"刚认识", "熟络", "老朋友"}


class RelationshipStage(Stage):
    name = "relationship"

    def run(self, ctx: StageContext) -> StageResult:
        spec = ctx.spec
        rel = spec.setdefault("relationship", {})

        # If batch already gave stage + intimacy and >=1 shared_memory we can
        # skip; PRD says shared_memories are agent-thinking territory though.
        need_agent = (
            not rel.get("stage")
            or rel.get("intimacy") is None
            or not rel.get("shared_memories")
        )

        if need_agent:
            task_frontmatter = {
                "friend_id": ctx.friend_id,
                "stage": "relationship",
                "schema_keys_to_fill": [
                    "relationship.stage (enum: 刚认识/熟络/老朋友)",
                    "relationship.intimacy (int 0..100)",
                    "relationship.shared_memories (2–3 items)",
                    "relationship.known_for_days (optional)",
                    "relationship.shared_pais (optional)",
                ],
                "template_to_render": "templates/layers/L3_relationship.md.tmpl",
                "out_path": str(self.out_md_path(ctx).relative_to(ctx.friend_dir.parent)),
            }
            body = _relationship_task_body(spec)

            def validator(fm: dict[str, Any]) -> list[str]:
                errs: list[str] = []
                patch = fm.get("schema_patch") or {}
                r = (patch.get("relationship") or {}) if isinstance(patch, dict) else {}
                stg = r.get("stage") or rel.get("stage")
                if not stg:
                    errs.append("relationship.stage missing")
                elif stg not in STAGE_VALUES:
                    errs.append(f"stage must be in {sorted(STAGE_VALUES)}; got {stg!r}")
                inti = r.get("intimacy")
                if inti is None:
                    inti = rel.get("intimacy")
                if inti is None:
                    errs.append("relationship.intimacy missing")
                elif not isinstance(inti, int) or not (0 <= inti <= 100):
                    errs.append(f"intimacy must be int 0..100; got {inti!r}")
                sm = r.get("shared_memories") or rel.get("shared_memories") or []
                if not isinstance(sm, list) or not sm:
                    errs.append("shared_memories must be a non-empty list")
                # consistency: 老朋友 with low intimacy is suspicious
                if stg == "老朋友" and isinstance(inti, int) and inti < 50:
                    errs.append(f"intimacy={inti} 与 stage='老朋友' 不自洽 (应≥50)")
                if stg == "刚认识" and isinstance(inti, int) and inti > 50:
                    errs.append(f"intimacy={inti} 与 stage='刚认识' 不自洽 (应≤50)")
                return errs

            return self.gate_on_out_md(
                ctx,
                task_frontmatter=task_frontmatter,
                task_body=body,
                validator=validator,
            )

        return StageResult(status=STAGE_DONE)


def _relationship_task_body(spec: dict[str, Any]) -> str:
    return f"""# Stage: relationship — 关系阶段 + 共同记忆（L3）

## Friend so far
```json
{json.dumps(spec, ensure_ascii=False, indent=2)}
```

## 你要做的

1. **stage** — 三选一：`刚认识` / `熟络` / `老朋友`
2. **intimacy** — 0..100 的整数。**严格按 stage 配比**：
   - 刚认识 → 0..30
   - 熟络   → 31..70
   - 老朋友 → 71..100
   ⚠️ 这个数字**绝不**会出现在用户能看到的回复里，只用来塑形态度。
3. **shared_memories** — 2–3 条具体的"我们一起经历过 X"。**具体大于抽象**：
   - ✗ "我们聊过很多" → 太空
   - ✓ "上次你下大雨那天忘带伞，我陪你在便利店等了 40 分钟"
4. **known_for_days** (可选) — 与 stage 协调。
5. **shared_pais** (可选, PRD C4) — 1–2 个兴趣社群标签。

## 输出格式

```markdown
---
schema_patch:
  relationship:
    stage: 熟络
    intimacy: 55
    known_for_days: 120
    shared_memories:
      - "..."
      - "..."
    shared_pais: ["..."]
rendered_layer: L3
---

# L3 (rendered)
<填好的 L3 模板正文>
```

## 约束（PRD C 组）
- intimacy 数字**绝不**进 system prompt 字面量（模板已写好"严禁说出"，遵守即可）
- shared_memories 不要"AI 朋友标准 2 条"，要有当事人感
"""
