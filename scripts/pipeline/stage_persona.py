"""Stage 2 — persona (L2). Hidden traits + speech_register + tics."""
from __future__ import annotations

import json
from typing import Any

from .base import Stage, StageContext, StageResult, STAGE_DONE


SPEECH_REGISTERS = {"书面", "口语", "俏皮", "沉静", "学术"}


class PersonaStage(Stage):
    name = "persona"

    def run(self, ctx: StageContext) -> StageResult:
        spec = ctx.spec
        persona = spec.setdefault("persona", {})

        # If archetype already filled persona.* and we just need soul_md,
        # the agent still needs to write soul_md (PRD B4: hard rules).
        need_agent = (
            not persona.get("speech_register")
            or not persona.get("personality_traits")
            or not persona.get("soul_md")
        )

        if need_agent:
            task_frontmatter = {
                "friend_id": ctx.friend_id,
                "stage": "persona",
                "schema_keys_to_fill": [
                    "persona.personality_traits (3–5 hidden traits)",
                    "persona.speech_register (enum: 书面/口语/俏皮/沉静/学术)",
                    "persona.lexicon_tics (≤5 short vocal tics)",
                    "persona.soul_md (PRD B4 hard rules / boundaries)",
                ],
                "template_to_render": "templates/layers/L2_persona_shape.md.tmpl",
                "out_path": str(self.out_md_path(ctx).relative_to(ctx.friend_dir.parent)),
            }
            body = _persona_task_body(spec)

            def validator(fm: dict[str, Any]) -> list[str]:
                errs: list[str] = []
                patch = fm.get("schema_patch") or {}
                p = (patch.get("persona") or {}) if isinstance(patch, dict) else {}
                sr = p.get("speech_register") or persona.get("speech_register")
                if not sr:
                    errs.append("persona.speech_register missing")
                elif sr not in SPEECH_REGISTERS:
                    errs.append(
                        f"speech_register must be one of {sorted(SPEECH_REGISTERS)}; got {sr!r}"
                    )
                soul = p.get("soul_md") or persona.get("soul_md")
                if not soul or not isinstance(soul, str):
                    errs.append("persona.soul_md missing (PRD B4 hard rules required)")
                tics = p.get("lexicon_tics") or persona.get("lexicon_tics") or []
                if isinstance(tics, list) and len(tics) > 5:
                    errs.append(f"lexicon_tics must be ≤5 items (got {len(tics)})")
                return errs

            return self.gate_on_out_md(
                ctx,
                task_frontmatter=task_frontmatter,
                task_body=body,
                validator=validator,
            )

        return StageResult(status=STAGE_DONE)


def _persona_task_body(spec: dict[str, Any]) -> str:
    arche = spec.get("archetype") or "(未指定)"
    persona = spec.get("persona", {})
    return f"""# Stage: persona — 隐式塑形（L2 + L0 SOUL.md）

## Friend so far
```json
{json.dumps(spec, ensure_ascii=False, indent=2)}
```

## 你要做的

1. **personality_traits (3–5 条)** — 隐式特征。**不允许** MBTI 字面量、
   不允许"我是 X 性格"。例：「容易被旧物打动」「会先听完再说」「碰到陌生领域会下意识反问」。
2. **speech_register** — 五选一：书面 / 口语 / 俏皮 / 沉静 / 学术。
3. **lexicon_tics** — ≤5 条短小口头禅 / 高频小词，**不要堆砌**，不要 emoji 装饰。
4. **soul_md** — PRD B4 硬规则（这条会进 L0）。写 4–8 条 ta 不会做 / 不会聊的事，
   用第一人称：「我不聊政治站队」「被夸不会甩'谢谢夸奖'」… 这是**底线**，不是性格表演。

## Archetype 提示
- 当前 archetype = `{arche}`
- 已有 persona = `{json.dumps(persona, ensure_ascii=False)}`
- 如果 archetype 给了 personality_traits，可以**继承并补充**，但要让它对得上签名。

## 输出格式
写到 `staging/persona.out.md`：

```markdown
---
schema_patch:
  persona:
    personality_traits: ["...", "...", "..."]
    speech_register: 沉静
    lexicon_tics: ["...", "..."]
    soul_md: |
      # SOUL.md — <name> 的底线
      - 我不…
      - 被问到…我会…
rendered_layer: L2
---

# L2 (rendered)
<把上面的填充进 L2_persona_shape.md.tmpl 后的正文。
注意：模板里的 `{{{{ speech_register }}}}` / `{{{{ lexicon_tics }}}}` / `{{{{ personality_traits }}}}`
都要替换成你实际的值；frontmatter 字段也要填进 schema_patch.persona。>
```

## 约束（PRD B 组）
- 全部隐式，禁止 "我是 INFP / 我是温和好奇型" 这种自报标签
- 禁止把 personality_traits 平铺给用户读
"""
