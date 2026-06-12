---
name: ai-friend-factory
description: 批量创建可插拔 AI 好友人设工厂。Triggers：批量创建AI好友, AI好友工厂, AI friend factory, create AI friends, batch persona generation, AI好友生产线, 生成AI朋友圈, 人设流水线, ai-friend-factory. 7 层 prompt 模板（L0身份契约 → L6工具路由），多模态朋友圈（nano-banana-pro / seedance / opencli 抓 xhs/bili 链接做本地转发卡片），knowledge 域走 deep_research（brave + web-access + agent-browser），技能用 find-skills，前端用 huashu-design 出 5 屏 iOS prototype。脚本只做确定性活（渲染/校验/调 CLI/续跑），所有创意 + 评分由装载本 skill 的 agent 在 staging 文件里完成（不嵌 Anthropic SDK）。默认串行 + 断点续跑。
compatible-skills:
  - huashu-design
  - nano-banana-pro
  - seedance-prompt-zh
  - opencli-oneshot
  - opencli-usage
  - find-skills
  - web-access
  - brave-search
  - agent-browser
metadata:
  prd: AI好友创建.pdf
  data_contract: scripts/schemas/friend.schema.json
  concurrency: serial-with-resume
  research_budget:
    urls_per_domain: 8
    tokens_per_domain: 30000
  llm_in_scripts: false
  agent_loop: staging-task-md
---

# ai-friend-factory

批量创建 AI 好友人设的编排型 skill。**脚本是工具，agent 是思考器**。

## 触发场景

当用户说：
- "批量创建 N 个 AI 好友" / "AI 好友工厂" / "create AI friends" / "batch persona generation"
- 配合一份 archetype 偏好或 batch.json
- 想要把已经手写好的 friend.json 跑一遍流水线生成 system_prompt + 朋友圈 + 知识库 + 评测报告

## 核心架构原则（必读）

> **脚本不调 LLM，agent 不写脚本。**

- `scripts/` 下所有代码都是确定性工具：模板渲染、JSON schema 校验、subprocess 调外部 CLI、写 `.state.json` 续跑断点、跑确定性评测指标。
- **不**嵌入 Anthropic SDK / OpenAI / 任何远程模型调用。`claude-api` skill 在本项目用不到。
- 所有需要"想"的环节（写 signature、塑人设语言、写朋友圈文案、deep_research 的 digest、4 维主观评分）由**装载本 skill 的 Claude agent 自己**完成。
- 配合方式：脚本在 `staging/<friend>/<stage>.task.md` 里写规约 → agent 读后写 `staging/<friend>/<stage>.out.md` → orchestrator `--resume` 合并 → 进下一 stage。

## 7 层 Prompt 模板（L0–L6）

| 层 | 文件 | PRD 组 | 语义 |
|---|---|---|---|
| L0 | `templates/layers/L0_base_contract.md.tmpl` | 全局 | 第一人称 + SOUL.md 硬规则 + 拒答风格 |
| L1 | `templates/layers/L1_identity.md.tmpl` | A | 身份卡 |
| L2 | `templates/layers/L2_persona_shape.md.tmpl` | B | **隐式**人设（不平铺标签） |
| L3 | `templates/layers/L3_relationship.md.tmpl` | C | 关系阶段 + 亲密度内化态度 |
| L4 | `templates/layers/L4_dynamics.md.tmpl` | D | 朋友圈节奏 + 主题种子库 |
| L5 | `templates/layers/L5_capability.md.tmpl` | F | 喜欢/擅长/指导 |
| L6 | `templates/layers/L6_tool_routing.md.tmpl` | E+F | intent → skill 路由 |

模板用 frontmatter 声明 `requires` / `optional` / `after`，`scripts/render/layer_renderer.py` 拓扑排序后拼成 `system_prompt.md`。

## 入口

```bash
# 批量跑（串行 + 断点续跑）
uv run ~/.claude/skills/ai-friend-factory/scripts/orchestrator.py \
  --batch /path/to/batch.json \
  --out /path/to/out/ \
  --resume
```

orchestrator 跑到需要思考的 stage 时会**停下来**写 `staging/<friend>/<stage>.task.md`，然后退出并提示 agent 处理。agent 完成 `staging/<friend>/<stage>.out.md` 后，再次 `--resume` 即可继续。

## 核心子 skill 调用

| 用途 | 子 skill | 命令 |
|---|---|---|
| 头像 / 朋友圈图 | nano-banana-pro | `uv run ~/.claude/skills/nano-banana-pro/scripts/generate_image.py --prompt ... --filename ... --resolution 1K` |
| 朋友圈视频 prompt | seedance-prompt-zh | `Skill /seedance-prompt-zh` |
| 朋友圈"转发"小红书/B站 | opencli | `opencli xiaohongshu hot --topic ... -f json` / `opencli bilibili trending -f json` |
| 技能候选 | find-skills | `npx skills find "<query>" --json` |
| 知识领域材料抓取 | web-access + brave-search + agent-browser | 由 `scripts/generators/gen_search.py` 串起来 |

## 前后端拆分

用户用 ai-friend-factory 时，应**并行 spawn**两个 sub-agent：

1. **FE agent**（装 huashu-design）：读 `assets/frontend_brief.md` + `assets/ui_data_contract.md`，按 5 屏 iOS prototype 规约出 HTML，跑 Playwright，落 `assets/prototype/`。
2. **BE agent**（executor，建议 opus）：读 `references/architecture.md` + `scripts/staging/README.md`，按 §6 表实现脚本，跑 1 个 demo friend 端到端 → `out/demo/`。

两边共享单一事实源：`scripts/schemas/friend.schema.json`。

## 流水线 stage 速查

```
identity → persona → relationship → dynamics → capability → knowledge → tools → eval
   ↓         ↓           ↓              ↓             ↓           ↓        ↓      ↓
 头像/L1    L0+L2       L3        文/图/视频/转发  skills选择  kb/digest  L6   报告
   ↓         ↓           ↓              ↓             ↓           ↓        ↓      ↓
脚本+agent  agent     agent     脚本调CLI+agent  脚本+agent  脚本+agent  agent  脚本+agent
```

## 评测（PRD §三）

`scripts/evaluator.py` 跑确定性指标（Shannon 熵 / CLIP 相似度 / 引用 URL 计数 / schema 校验 / AI slop 字符串黑名单）。

agent 读 `staging/<friend>/eval.task.md` → 写 `out/<friend>/eval/scores.json`（4 维 0–10 分）→ evaluator 合并出 `eval_report.json`。任一分 < 6 → `needs_revision: true` → `--resume --rerun-stage <name>`。

## 关键文档

- `references/architecture.md` — 整体架构 + 数据流
- `references/prd_mapping.md` — PRD A–F 字段 → L0–L6 映射
- `references/prompt_layering.md` — 7 层设计哲学
- `scripts/staging/README.md` — task.md / out.md 通信协议
- `assets/frontend_brief.md` — FE agent 任务书
- `assets/ui_data_contract.md` — 5 屏 ↔ schema 映射

## 不做的事

- 不真发布到小红书/B站（opencli 只抓链接元数据做"本地朋友圈转发"）
- 不并发（默认串行 + `.state.json` 续跑）
- 不在脚本里嵌 LLM
- 不在 L2/L3 暴露 MBTI/亲密度数值字面量（PRD 隐式规约）
