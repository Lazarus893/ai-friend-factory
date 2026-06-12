"""Stage 7 — tools (L6 intent → skill mapping)."""
from __future__ import annotations

import json
from typing import Any

from .base import Stage, StageContext, StageResult, STAGE_DONE


DEFAULT_TOOLS: dict[str, str] = {
    "实时/时效信息查询": "brave-search → web-access",
    "登录态网站抓取": "agent-browser",
    "生成头像/朋友圈图": "nano-banana-pro",
    "生成短视频": "seedance-prompt-zh",
    "抓小红书帖子做转发素材": "opencli xiaohongshu hot",
    "抓 B 站视频做转发素材": "opencli bilibili trending",
    "找新技能/能力": "find-skills",
    "知识库内查询": "kb/*.md (本地)",
}


class ToolsStage(Stage):
    name = "tools"

    def run(self, ctx: StageContext) -> StageResult:
        spec = ctx.spec
        tools = spec.get("tools")

        # If batch declared a tools mapping → keep it.
        # Else: optional agent input. If no out.md and no batch tools,
        # we accept the default mapping silently to avoid blocking demo.
        if tools:
            return StageResult(status=STAGE_DONE)

        out_path = self.out_md_path(ctx)
        if out_path.exists():
            # Same gate path as other stages.
            task_frontmatter = {
                "friend_id": ctx.friend_id,
                "stage": "tools",
                "schema_keys_to_fill": ["tools (intent → skill name map)"],
                "template_to_render": "templates/layers/L6_tool_routing.md.tmpl",
                "out_path": str(out_path.relative_to(ctx.friend_dir.parent)),
            }
            return self.gate_on_out_md(
                ctx,
                task_frontmatter=task_frontmatter,
                task_body=_tools_task_body(spec),
            )

        # No agent input → use defaults; this is L6's documented fallback.
        spec["tools"] = dict(DEFAULT_TOOLS)
        return StageResult(status=STAGE_DONE)


def _tools_task_body(spec: dict[str, Any]) -> str:
    return f"""# Stage: tools — Intent → Skill 路由表（L6）

## Friend so far
```json
{json.dumps(spec, ensure_ascii=False, indent=2)}
```

## 你要做的（可选；不写就走默认表）

为这位 friend 定制 4–10 条 intent → skill 映射。
默认表：
{json.dumps(DEFAULT_TOOLS, ensure_ascii=False, indent=2)}

## 输出格式（如果你想覆盖默认）

```markdown
---
schema_patch:
  tools:
    "intent A": "skill X"
    "intent B": "skill Y"
rendered_layer: L6
---

# L6 (rendered)
<填好的 L6 模板正文>
```
"""
