# Architecture — ai-friend-factory

## 一句话

**脚本是工具，agent 是思考器。** orchestrator 在每个需要思考的 stage 暂停，把任务规约写到 staging/，等 agent 完成后 `--resume` 继续。

## 数据流

```
batch.json (前端 huashu-design 屏1 emit / 用户手写)
   │
   ▼ jsonschema.validate
orchestrator.py
   │
   ├─→ for friend in batch.friends:
   │       ├─ stage_identity   ─┐
   │       ├─ stage_persona     │  每个 stage：
   │       ├─ stage_relationship│   1) 跑确定性子步骤（CLI / render）
   │       ├─ stage_dynamics    │   2) 写 staging/<stage>.task.md
   │       ├─ stage_capability  │   3) exit if pending
   │       ├─ stage_knowledge   │   4) on --resume：merge .out.md → FriendSpec
   │       ├─ stage_tools       │   5) 写 .state.json
   │       └─ stage_eval        ─┘
   │
   ├─→ render/layer_renderer.py（拓扑 + Jinja）→ out/<id>/system_prompt.md
   │
   ├─→ generators/*（subprocess 调外部 CLI）
   │       gen_image  → nano-banana-pro
   │       gen_video  → 校验 agent 写的 seedance prompt JSON
   │       gen_share  → opencli xhs/bili (抓链接元数据)
   │       gen_skills → npx skills find
   │       gen_search → brave + web-access + agent-browser → raw.md
   │
   └─→ evaluator.py（确定性指标 + 读 agent 写的 scores.json）→ eval_report.json
```

## 输出布局

```
out/<friend_id>/
├ profile.json              # 最终 FriendSpec（schema-valid）
├ system_prompt.md          # L0..L6 拼接好
├ avatar.png                # nano-banana-pro 出的
├ layers/                   # 单层渲染中间产物
│   ├ L0.md ... L6.md
├ moments/
│   ├ post-001.md           # text post
│   ├ post-002.png          # image post
│   ├ post-003.seedance.json # video prompt（待 seedance 跑）
│   └ post-004.share.json   # 转发的 xhs/bili 元数据
├ kb/
│   ├ <domain1>.md          # agent 做的 digest
│   └ <domain1>.raw.md      # gen_search 抓的原始 8 篇
├ eval/
│   ├ scores.json           # agent 写的 4 维主观分
│   └ samples.md            # 评测用的采样 prompt + 回复
├ eval_report.json          # evaluator.py 合并的最终报告
├ staging/                  # 脚本 ↔ agent 通信
│   ├ <stage>.task.md
│   └ <stage>.out.md
└ .state.json               # 续跑断点
```

## 设计原则

1. **单一事实源**：`scripts/schemas/friend.schema.json` 是前端表单、batch 输入、orchestrator 中间态、profile.json 输出的共同契约。
2. **模板可拼接可插拔**：每个 layer 自带 frontmatter 声明依赖，新增 / 删除 / 重写一层不影响其他层。
3. **续跑友好**：`.state.json` 记录每个 stage 的状态，agent 可以中断后再 `--resume`；单 stage 失败可 `--rerun-stage <name>`。
4. **不嵌 LLM**：脚本不调任何远程模型 API，因此**无需任何 API Key 即可运行**确定性部分。"创意"开销留给当前 agent。
5. **隐式人设**：B/C 组的 MBTI / personality_traits / intimacy 数值**禁止**出现在最终 system prompt 的字面量里 —— 它们只用来塑形语言。

## 与 PRD 对应

- §一 C 端表现 A–F 组 → friend.schema.json 字段 + L0–L6 模板
- §二 供给生产线 → orchestrator + pipeline + generators
- §三 评测 → evaluator.py（确定性）+ agent eval task（主观）

## 与其他 skill 的关系

ai-friend-factory 不替代任何已有 skill，它**编排**它们：

- huashu-design：前端 5 屏配置 UI 的实现工具
- nano-banana-pro：图片生成的执行器
- seedance-prompt-zh/en：视频 prompt 设计的咨询者（agent 直接走 Skill 工具调用，脚本只负责落盘）
- opencli-*：抓 xhs/bili 链接元数据的 CLI 适配器
- find-skills：技能候选发现
- web-access / brave-search / agent-browser：deep_research 的三件套
