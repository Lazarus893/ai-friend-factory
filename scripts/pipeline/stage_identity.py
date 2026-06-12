"""Stage 1 — identity.

Deterministic:
- Apply archetype defaults (if archetype set & fields missing).
- Render L1 if `name` + `signature` already present.

Agent-thinking required:
- Write `signature` (≤30 chars, first-person) if missing.
- Provide an `avatar_prompt` (seed for nano-banana-pro). The orchestrator
  itself will run gen_image only AFTER signature is set, on the next
  resume call. (We keep stages simple — image generation is triggered
  here when prompt is supplied; otherwise we mock.)
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .base import Stage, StageContext, StageResult, STAGE_DONE


class IdentityStage(Stage):
    name = "identity"

    def run(self, ctx: StageContext) -> StageResult:
        spec = ctx.spec

        # 1. Apply archetype defaults if we haven't yet.
        archetype = spec.get("archetype")
        if archetype:
            arch_path = ctx.archetypes_dir / f"{archetype}.json"
            if arch_path.is_file():
                arch = json.loads(arch_path.read_text(encoding="utf-8"))
                # Fill only missing keys; never overwrite user-provided values.
                for top_key, top_val in arch.items():
                    if top_key == "archetype":
                        continue
                    if top_key not in spec or spec[top_key] in (None, "", [], {}):
                        spec[top_key] = top_val
                    elif isinstance(top_val, dict) and isinstance(spec[top_key], dict):
                        for k, v in top_val.items():
                            spec[top_key].setdefault(k, v)

        # 2. Need `signature`? If not provided, ask the agent.
        if not spec.get("signature"):
            task_frontmatter = {
                "friend_id": ctx.friend_id,
                "stage": "identity",
                "schema_keys_to_fill": [
                    "signature",
                    "avatar_prompt (used by nano-banana-pro; not stored in profile)",
                ],
                "template_to_render": "templates/layers/L1_identity.md.tmpl",
                "out_path": str(self.out_md_path(ctx).relative_to(ctx.friend_dir.parent)),
            }
            body = _identity_task_body(spec)

            def on_merge(fm: dict[str, Any], body: str) -> None:
                # Agent may include `avatar_prompt` in frontmatter; capture it
                # into a sidecar so the deterministic image step can use it.
                prompt = fm.get("avatar_prompt") or fm.get("avatar")
                if isinstance(prompt, str) and prompt.strip():
                    (ctx.staging_dir / "avatar_prompt.txt").write_text(
                        prompt.strip(), encoding="utf-8"
                    )

            def validator(fm: dict[str, Any]) -> list[str]:
                errs: list[str] = []
                patch = fm.get("schema_patch") or {}
                sig = patch.get("signature") if isinstance(patch, dict) else None
                if not sig or not isinstance(sig, str):
                    errs.append("schema_patch.signature missing or not a string")
                elif len(sig) > 30 or len(sig) < 2:
                    errs.append(f"signature must be 2..30 chars (got {len(sig)})")
                return errs

            return self.gate_on_out_md(
                ctx,
                task_frontmatter=task_frontmatter,
                task_body=body,
                on_merge=on_merge,
                validator=validator,
            )

        # 3. Avatar — if there is an avatar prompt seed and no avatar.png yet,
        #    we trigger gen_image. To keep this stage 100% deterministic we
        #    only run when an explicit prompt sidecar exists.
        avatar_path = ctx.friend_dir / "avatar.png"
        prompt_sidecar = ctx.staging_dir / "avatar_prompt.txt"
        if not avatar_path.exists() and prompt_sidecar.exists():
            from generators.gen_image import ImageGenerator

            prompt = prompt_sidecar.read_text(encoding="utf-8").strip()
            try:
                ImageGenerator().build(
                    spec, self.task_md_path(ctx),
                    prompt=prompt,
                    out_path=avatar_path,
                )
                spec["avatar"] = str(avatar_path.relative_to(ctx.friend_dir))
            except Exception as exc:  # noqa: BLE001
                # Avatar is non-blocking — log and move on.
                print(f"WARN: avatar generation failed for {ctx.friend_id}: {exc}")

        return StageResult(status=STAGE_DONE)


def _identity_task_body(spec: dict[str, Any]) -> str:
    arche = spec.get("archetype") or "(未指定)"
    name = spec.get("name") or "(未指定)"
    creator = spec.get("creator") or "(未指定)"
    return f"""# Stage: identity — 给好友写身份卡

## Friend so far
```json
{json.dumps(spec, ensure_ascii=False, indent=2)}
```

## 你要做的

1. **写一句话签名**（第一人称、≤30 字、不要广告腔）
   - PRD A3: "我是…/我喜欢…/我在…" 这种调子，但不要字面套用
   - 不要复读 archetype 名字，不要平铺 MBTI

2. **写 avatar_prompt**（一句给 nano-banana-pro 的中文/英文 prompt seed）
   - 描述外观/光线/氛围；**不要**写"AI 头像"、"卡通插画"这种 AI slop 词
   - 控制在 1–2 句

## 上下文
- 名字：{name}
- 底色（archetype）：{arche}
- 介绍人：{creator}

## 输出格式
写到 `staging/identity.out.md`：

```markdown
---
schema_patch:
  signature: <一句话签名>
avatar_prompt: <prompt seed>
---

# notes (optional)
<可选：你为什么这样写>
```

合并时 orchestrator 会把 `signature` deep-merge 进 FriendSpec，
把 `avatar_prompt` 写到 `staging/avatar_prompt.txt`，下一步触发 nano-banana-pro。
"""
