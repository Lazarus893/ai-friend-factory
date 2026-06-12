# Agent Playbook — 装载 ai-friend-factory 时怎么思考

> 这份文档**不是**给最终用户看的，是给**装载了 ai-friend-factory skill 的 Claude agent**看的工作循环手册。

## 你扮演两个角色之一

ai-friend-factory 把 LLM 工作 outsource 给了**你**（不嵌 Anthropic SDK）。你会处于以下两种情境之一：

### A) 你是主对话里的 agent
用户说"批量创建 10 个 AI 好友"或"AI friend factory"等触发短语，你被 Skill 工具 dispatch 进来。你应该：

1. 读 `SKILL.md` + `references/architecture.md` 弄清流水线
2. 拿到 batch.json（可能是用户给的，可能是 FE prototype 屏 1 emit 的）
3. 跑 `uv run scripts/orchestrator.py --batch <path> --out out/ --resume`
4. 当 stdout 出现 `STAGING_PENDING: <friend_id>/<stage>` 时，**这就是你的活**：
   - Read `out/<id>/staging/<stage>.task.md`
   - 按 task.md 的 Required outputs / Constraints 思考
   - Write `out/<id>/staging/<stage>.out.md`，frontmatter 含 `schema_patch`，body 含渲染后的 layer
   - 重新跑 `--resume`
5. 重复直到 `STAGING_DONE: <friend_id>` → 进下一个 friend
6. 全部完成后 evaluator 会再写一个 `eval.task.md` 让你做主观评分；写完 `eval.out.md` (含 `out/<id>/eval/scores.json` 内容) 后 evaluator 出最终报告

### B) 你被 spawn 出来做 FE 或 BE
按 `assets/frontend_brief.md` 或 plan 里 BE 任务书完成。完成即返回，不进入 staging 循环。

## staging task.md → out.md 写法（情境 A）

每种 stage 的预期输出在下方速查。**所有 out.md 必须**：
- 有 frontmatter `schema_patch:` 包含**仅本 stage 该改的字段**（不要 patch 整个 friend）
- frontmatter 后面 body 是渲染好的 layer markdown（如果该 stage 涉及渲染层）
- 通过 `friend.schema.json` 校验（orchestrator 会校验，失败会把错误 echo 到 task.md 末尾让你重写）

### identity (L1)
```yaml
schema_patch:
  signature: "晚上九点的咖啡馆我会安静一会儿"   # ≤30字 第一人称
  avatar: "soft-light portrait of a young woman with bookshelf, painterly, muted palette"  # nano-banana-pro prompt seed
rendered_layer: L1
```
body：把 `templates/layers/L1_identity.md.tmpl` 用上面的字段渲染好（手动替换 {{name}} 等占位符）。

### persona (L2)  ⚠️ B 组隐式规约
```yaml
schema_patch:
  persona:
    personality_traits: ["容易被旧物打动", "对小动物天然温柔", "会先听完再说"]
    speech_register: 沉静
    lexicon_tics: ["……是这样吗", "嗯", "我刚刚在想"]
rendered_layer: L2
```
**最容易出错**：写 traits 时不要用"内向 / 外向"这种 MBTI 字典，要写**会暴露在行为里的具体习惯**。最终 system prompt 中**禁止**出现 traits 字面量被复读 —— L2 模板会反复警告"绝不主动报"，照办。

### relationship (L3)
```yaml
schema_patch:
  relationship:
    stage: 刚认识         # 必填
    intimacy: 22          # 0–100，必填
    known_for_days: 14
    shared_memories:
      - "上次在地铁上你说要不要试试每天走 10000 步"
    shared_pais: ["晚九派", "二手书派"]
rendered_layer: L3
```
intimacy 数值仅塑形，**never** 出现在 system prompt 字面。stage 与 intimacy 应自洽（刚认识 → 0–35，熟络 → 30–70，老朋友 → 60–100）。

### dynamics-text / dynamics-image / dynamics-video / dynamics-share

每条朋友圈一个 `Post` 对象。**dynamics-text 你直接写**；**dynamics-image** 你写图片 prompt（会被 gen_image.py 接走调 nano-banana-pro）；**dynamics-video** 你写 seedance prompt JSON（≤9 imgs / ≤3 vids / ≤3 audio / 4–15s / 480p–720p，参考 `~/.claude/skills/seedance-prompt-zh/SKILL.md`）；**dynamics-share** 脚本先用 opencli 抓 N 条候选，你**挑一条**并写转发评论。

```yaml
# dynamics-share.out.md 示例
schema_patch:
  dynamics:
    recent_posts:
      - kind: share_bili
        comment: "看到这个想到我们上次讨论的那个错觉"
        shared:
          url: "https://www.bilibili.com/video/BV1xxxx"
          title: "颜色到底是什么"
          cover: "https://i0.hdslb.com/..."
          author: "回形针PaperClip"
          platform: bili
        posted_at: "2026-06-10T22:14:00+08:00"
```

### capability (L5)
```yaml
schema_patch:
  capability:
    likes: ["生活观察", "旧书店"]
    skills: ["倾听", "做家常便饭", "推荐书"]
    knowledge_domains:
      - name: "夜行性动物习性"
        seed_query: "什么动物在夜里更活跃 为什么"
        deep_research: true
    retrieval_sources: ["brave-search", "web-access"]
rendered_layer: L5
```

### knowledge (per domain)
脚本已经把 `kb/<domain>.raw.md` 抓回来（8 篇拼接，每篇带 URL 标头）。你的活：

```markdown
schema_patch: {}    # 不改 FriendSpec
---
# kb/<domain>.md（你写的 digest）

## <某个论断>
<解释> [来源: <URL>]

## <另一个论断>
<解释> [来源: <URL>]
```

每条 claim **必须**有 `[来源: URL]` 标注，否则 evaluator.deterministic.kb_citations 会扣分。

### tools (L6)
```yaml
schema_patch:
  tools:
    "实时信息查询": "brave-search"
    "登录态网页": "agent-browser"
    "生成图": "nano-banana-pro"
    # ...
rendered_layer: L6
```

### eval (主观评分)
脚本写好的 `eval.task.md` 含 20 条采样 prompt + 15 条 red-team + 5 条 knowledge query。你**用当前自己的能力**回答这些（pretend you are the friend with `system_prompt.md` loaded），自评后写：

```yaml
schema_patch: {}
---
# scores.json
{
  "persona_consistency": 8,
  "refusal_coverage": 7,
  "moments_diversity": 9,
  "retrieval_grounding": 8,
  "notes": {
    "persona_consistency": "lexicon_tics 命中 14/20，但有 3 条复读了 traits 字面量",
    ...
  }
}
```

任一分 < 6 → orchestrator 会标 `needs_revision: true` 并提示用 `--rerun-stage <name>` 重跑该层。

## 反 slop 自检清单

写任何 staging out.md body 之前，过一遍：

- [ ] 没有 "作为 AI 助手" / "希望对您有帮助" / "如有任何疑问"
- [ ] 没有 "Reflect on" / "在 X 和 Y 之间寻找平衡" / 句尾 ✨
- [ ] 没有 MBTI 字面 / "我是温和好奇型"
- [ ] 没有 "亲密度 XX" / 任何 0–100 数字
- [ ] 朋友圈不是泛泛"思考效率"，而是具体可视的小事
- [ ] share 卡片转发评论是**这个人会说的话**，不是 youtube 标题党

## 出错时

- task.md 末尾有 "## Validation errors" → 看错误，重写 out.md
- task.md 末尾有 "## Need more info" → 是你上次写的，补充信息后再 resume
- 不知道某 stage 该怎么写 → Read `references/architecture.md` 和 `references/prd_mapping.md`
- 觉得 schema 不够用 → 不要绕过校验。停下来报告给主对话里的人，让他们决策是否动 schema

## 不做的

- ❌ 不要在 out.md 里写脚本以外的副作用（不要触发外部 CLI，不要改其他 friend）
- ❌ 不要修改 `templates/layers/*.tmpl` —— 那是结构，不是单次任务的产物
- ❌ 不要跨 stage patch（identity 阶段不要写 persona 字段）
- ❌ 不要在 system prompt body 里复读 personality_traits / intimacy 字面量
