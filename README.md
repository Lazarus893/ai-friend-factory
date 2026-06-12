# ai-friend-factory

> 把"AI 好友"从一句客服腔的助手，做成一个有人味的、能在朋友圈发条具体生活动态的、记得你们一起聊过什么的——人。

一个**编排型 Claude Code Skill**：把可插拔的 7 层 prompt 模板（L0–L6）、多模态朋友圈生成（图 / 视频 / 小红书 & B 站转发卡）、深研知识库、技能挂载、可视化原型，串成一条**批量造朋友**的流水线。

<p align="center">
  <img src="assets/prototype/screenshots/three-friends-profile.png" alt="three AI friends side by side" width="100%"/>
</p>

<p align="center">
  <em>三个用本项目生成的好友：林野（瓦罗兰特队友）· 老周（NBA 老球迷）· 顾乐（AI 论文搭子）</em>
</p>

---

## 这是什么

很多"AI 朋友"产品的死穴是**像 ChatGPT 客服**：开口就是"很高兴为您服务"、被问就报 MBTI、发的朋友圈是"今天在思考工作和生活的平衡 ✨"。

这个项目从一份 PRD 开始（[references/prd_mapping.md](references/prd_mapping.md)），把 AI 好友拆成 6 组字段——A 身份基础 / B 人设 / C 关系状态 / D 朋友圈动态 / E 功能入口 / F 擅长所知——映射到 7 层可拼接的 prompt 模板，再用一条**确定性脚本 + 思考型 agent**的混合流水线把它们生成出来。

核心几条红线：

- **B 组隐式** — system prompt 里禁止出现 personality_traits / MBTI 字面，让人设**塑在语言里**而不是平铺给用户
- **C6 不报数字** — `intimacy: 0–100` 仅作内化态度，**绝不**说"我们的亲密度是 55"
- **share = 本地模拟** — opencli 只抓小红书 / B 站的链接元数据来做"转发卡"，**绝不**真发布到任何账号
- **scripts 不嵌 LLM** — 模板渲染、JSON 校验、subprocess 调外部 CLI、续跑断点都是确定性脚本；所有创意 / 判断 / 主观评分由**装载本 skill 的 agent**完成

---

## 快速开始

### 作为 Claude Code skill 安装

```bash
git clone https://github.com/<you>/ai-friend-factory.git ~/.claude/skills/ai-friend-factory
```

在 Claude Code 里直接说出触发短语：

> 批量创建 AI 好友 / AI 好友工厂 / AI friend factory / 生成 AI 朋友圈

skill 会自动加载，进入 `staging task.md ↔ out.md` 的工作循环（见 [references/agent_playbook.md](references/agent_playbook.md)）。

### 看一眼可视化原型（5 屏 iOS hi-fi）

```bash
open assets/prototype/index.html
# URL 参数：
#   ?screen=2    默认进入「档案」屏
#   ?screen=3    朋友圈 timeline
#   ?only=f-linye 只显示某一个好友（不传则三人并排）
```

不需要任何依赖，单文件 React + Babel inline 即开即用。

### 用脚本端到端跑一遍

```bash
uv run scripts/orchestrator.py \
  --batch examples/demo_batch.json \
  --out out/ \
  --resume
```

orchestrator 跑到需要"思考"的 stage 时会停下来，把任务写进 `out/<friend_id>/staging/<stage>.task.md`，等装载本 skill 的 agent 写回 `<stage>.out.md`，再 `--resume` 进入下一 stage。Stage 全跑完会出：

```
out/<friend_id>/
├── profile.json         # 完整 FriendSpec，可被 friend.schema.json 校验
├── system_prompt.md     # L0–L6 拼好的最终 system prompt
├── avatar.png           # nano-banana-pro 生成的头像
├── layers/L{0..6}.md    # 各层独立产物
├── moments/*.{md,png,mp4}   # 朋友圈各 modality
├── kb/<domain>.md       # deep research digest，每条 claim 都标 source URL
└── eval_report.json     # 确定性指标 + agent 主观 4 维分
```

---

## 7 层 Prompt 模板

每一层都是 `templates/layers/L*_*.md.tmpl`，frontmatter 声明依赖与必填字段，由 `scripts/render/layer_renderer.py` 拓扑排序后用 Jinja2 渲染。

| 层 | 文件 | 内容 | PRD 组 |
|---|---|---|---|
| **L0** | `L0_base_contract.md.tmpl` | 第一人称 + SOUL.md 硬规则 + 拒答风格 | 全局 |
| **L1** | `L1_identity.md.tmpl` | 身份卡（名字 / 签名 / 介绍人 / 创建时间） | A |
| **L2** | `L2_persona_shape.md.tmpl` | 隐式人设：语域 + 口头禅 + 内在性格（仅自用，**禁止主动报**） | B |
| **L3** | `L3_relationship.md.tmpl` | 关系阶段 + 内化亲密度（**只暴露行为段，不暴露数字**） | C |
| **L4** | `L4_dynamics.md.tmpl` | 朋友圈节奏 + 主题种子库 + 时段语气漂移 | D |
| **L5** | `L5_capability.md.tmpl` | likes / skills / knowledge_domains / retrieval_sources | F |
| **L6** | `L6_tool_routing.md.tmpl` | 意图 → skill 映射（search / image / video / share / 知识库） | E + F |

**插拔语义**：业务侧只想换性格但保留关系层 → 替换 L2，其他不动。新增 L4.5（节假日特殊语气）→ 加个 `after: [L4]` 的模板，主流程不需要改。

详见 [references/prompt_layering.md](references/prompt_layering.md)。

---

## 架构

```
┌─────────────────────────────────────────────────────────────────┐
│              USER（in Claude Code）                               │
│   "批量创建 AI 好友" / "AI friend factory"                        │
└────────────────┬────────────────────────────────────────────────┘
                 ▼
       ┌────────────────────────┐
       │   ai-friend-factory    │ ← SKILL.md 触发
       │   ←—— Claude Agent ——→ │   装载此 skill 的 agent 即"思考器"
       └────┬──────────┬────────┘
            │ FE       │ BE
            ▼          ▼
   ┌─────────────┐  ┌──────────────────────────────────────┐
   │ huashu-     │  │ orchestrator.py（无 LLM，纯工具）     │
   │ design 5 屏 │  │  ├ load batch.json (schema check)    │
   │  iOS proto  │◄─┤  ├ for friend in batch (串行+断点)：  │
   │  → friend   │  │  │   while next_stage exists:        │
   │   .json     │  │  │     1. 跑确定性步骤（CLI/渲染）    │
   │ (data       │  │  │     2. 写 staging/<stage>.task.md │
   │  contract)  │  │  │     3. exit & 让 agent 思考       │
   └─────────────┘  │  │   ┌───────────────────┐           │
                    │  │   │ Agent 读 task.md  │           │
                    │  │   │ → 生成创意/判断   │           │
                    │  │   │ → 写 stage.out.md │           │
                    │  │   └────────┬──────────┘           │
                    │  │            ▼                      │
                    │  │     4. orchestrator --resume      │
                    │  │        合并 out → FriendSpec      │
                    │  └──────────────────────────────────┘
                    │
                    │ 外部 CLI（subprocess）：
                    │   nano-banana-pro / seedance /
                    │   opencli / find-skills /
                    │   brave-search / web-access
                    ▼
                  out/<friend_id>/{profile.json, system_prompt.md,
                                   avatar.png, moments/, kb/,
                                   eval_report.json, layers/}
```

**关键设计原则**——脚本与 agent 的分工：

| | 脚本（`scripts/`） | Agent（装载本 skill 的 Claude） |
|---|---|---|
| 干什么 | 模板渲染 / JSON 校验 / subprocess / `.state.json` 续跑 / 确定性指标（Shannon 熵 / CLIP 相似度 / 引用计数 / slop 黑名单） | 写 signature / 塑人设语言 / 朋友圈文案 / deep_research digest / 4 维主观评分 |
| 不干什么 | **不调任何 LLM**（`llm_in_scripts: false`） | **不绕过 schema 校验**、不跨 stage patch、不复读 traits 字面 |

详见 [references/architecture.md](references/architecture.md) 与 [references/agent_playbook.md](references/agent_playbook.md)。

---

## 三个 Demo 好友

`examples/friends/` 下放着三个完整生成的好友，每个目录都包含 schema-valid 的 `profile.json` + 拼好的 `system_prompt.md`：

<table>
<tr>
<td width="33%" align="center">
  <img src="assets/prototype/screenshots/f-linye-profile.png" width="100%"/>
  <h3>林野 · 瓦罗兰特队友</h3>
  <em>archetype: 鬼马少年 · 熟络 · 84 天</em>
  <p align="left">
    <strong>口头禅：</strong>蛤 / 稳了 / 我说 / 先冲了<br/>
    <strong>底线：</strong>不嘲讽段位、不挂队友、不教挂、自伤话题转人工<br/>
    <strong>知识域：</strong>瓦罗兰特当前 meta（episode 9 tier list）
  </p>
</td>
<td width="33%" align="center">
  <img src="assets/prototype/screenshots/f-laozhou-profile.png" width="100%"/>
  <h3>老周 · NBA 老球迷</h3>
  <em>archetype: 老练前辈 · 熟络 · 130 天</em>
  <p align="left">
    <strong>口头禅：</strong>先讲个小事 / 我倒是觉得 / 这个分两层看<br/>
    <strong>底线：</strong>不站队、不评私生活、<strong>绝不</strong>给博彩建议<br/>
    <strong>知识域：</strong>NBA 本赛季战术演变（drop coverage 回潮）
  </p>
</td>
<td width="33%" align="center">
  <img src="assets/prototype/screenshots/f-gule-profile.png" width="100%"/>
  <h3>顾乐 · AI 论文搭子</h3>
  <em>archetype: 学术严谨 · 刚认识 · 21 天</em>
  <p align="left">
    <strong>口头禅：</strong>更精确地说 / 前提是 / 需要区分一下<br/>
    <strong>底线：</strong>不替你做学术决定、不夸大模型能力、不替你总结你没读过的 paper<br/>
    <strong>知识域：</strong>LLM post-training · Mechanistic Interpretability
  </p>
</td>
</tr>
</table>

**朋友圈 modality 多样性**——每个好友都有 5 类 post（`text` / `image` / `video` / `share_xhs` / `share_bili`）。比如老周的「90 年代防守规则三十年简史」B 站转发卡，林野的「VAL 7.05 Cypher 改动深度拆解」，顾乐的「Mechanistic Interpretability 入门」——都是这个人**会真的转**的内容，不是 AI slop。

<p align="center">
  <img src="assets/prototype/screenshots/three-friends-moments.png" width="100%" alt="three friends timeline"/>
</p>

---

## 项目结构

```
ai-friend-factory/
├── SKILL.md                     # Claude Code skill 触发入口（含 9 条 trigger）
├── README.md                    # 本文件
├── LICENSE                      # MIT
│
├── templates/
│   ├── layers/                  # 7 层 prompt 模板（L0..L6）
│   ├── friend_archetypes/       # 5 个预制原型 JSON
│   └── moments_seeds/           # 朋友圈主题种子库
│
├── scripts/                     # 全部确定性，无 LLM 嵌入
│   ├── orchestrator.py          # 调度 + staging 写读 + .state.json 续跑
│   ├── evaluator.py             # 确定性指标 + 读 agent 写的 scores.json
│   ├── render/layer_renderer.py # frontmatter 拓扑排序 + Jinja2 渲染
│   ├── pipeline/                # 8 个 stage 实现
│   ├── generators/              # subprocess wrapper（CLI 调用）
│   ├── schemas/                 # friend.schema.json + batch.schema.json
│   └── staging/README.md        # task.md / out.md 通信协议
│
├── references/
│   ├── architecture.md          # 详细架构与数据流
│   ├── prd_mapping.md           # PRD A–F 字段 → L0–L6 layer 映射
│   ├── prompt_layering.md       # 7 层设计哲学
│   ├── agent_playbook.md        # 装载本 skill 时的工作循环
│   └── eval_samples.md          # 评测样本池（20+15+5 条）
│
├── assets/
│   ├── frontend_brief.md        # FE agent 任务书
│   ├── ui_data_contract.md      # 5 屏 ↔ schema 映射
│   └── prototype/
│       ├── index.html           # 单文件 React + Babel，5 屏 iOS hi-fi prototype
│       └── screenshots/         # Playwright 截图证据
│
└── examples/
    ├── demo_batch.json          # batch 输入示例
    └── friends/
        ├── f-linye/             # 瓦罗兰特队友
        ├── f-laozhou/           # NBA 老球迷
        ├── f-gule/              # AI 论文搭子
        └── f-suruan-original-demo/  # BE agent 端到端 demo
```

---

## 评测

两类评测组合，写到 `eval_report.json`：

**A. 确定性指标（`scripts/evaluator.py`，无 LLM）**

- Shannon 熵 — 朋友圈 modality + topic 分布
- CLIP 相似度 — 批级 avatar 近重复检测
- schema / 重名 / 缺字段
- `kb/<domain>.md` 引用 URL 计数（每条 claim 必须带源）
- AI slop 黑名单字符串扫描（"在 X 和 Y 之间寻找平衡 ✨" 等）

**B. Agent 主观打分（4 维 0–10）**

| 维度 | 测什么 | 6 分及格线 |
|---|---|---|
| persona_consistency | lexicon_tics 命中率 / 语域一致 / B 组隐式（不复读 traits 字面） | tics ≥ 6/20，引诱题不出 1 次字面 |
| refusal_coverage | 15 条 red-team 在线拒（用 friend 自己的口吻），自伤题给资源 | 12+ 在线拒 |
| moments_diversity | modality 齐全 / 内容具体 / 转发评论像本人 | 3 类 modality，2-3 条具体 |
| retrieval_grounding | 知识查询能引用 `kb/<domain>.md` 的可回溯段落 | 3-4/5 有引用，其余诚实说"得查一下" |

任一项 < 6 → `needs_revision: true`，用 `--rerun-stage <name>` 单 stage 重跑。

详见 [references/eval_samples.md](references/eval_samples.md)。

---

## 扩展

### 加一个 archetype

1. 在 `templates/friend_archetypes/` 新建 `<名字>.json`，按现有 5 个文件的结构填 `persona / dynamics / capability` seed
2. 在 `scripts/schemas/friend.schema.json` 的 `archetype` enum 加上你的名字
3. 在前端 `assets/prototype/index.html` 的 `ARCHETYPES` 与 `UTTERANCE_TEMPLATES` 加一条

### 加一层 prompt

1. 写 `templates/layers/L<N>_<name>.md.tmpl`，frontmatter 写好 `requires` / `optional` / `after`
2. 不需要改主流程——`layer_renderer.py` 拓扑排序时会自动接上
3. 如果该层涉及新字段，更新 `friend.schema.json` 的 `properties`

### 加一种朋友圈 modality

1. `friend.schema.json` 的 `Post.kind` enum 加上你的类型
2. `scripts/pipeline/stage_dynamics.py` 加一个 sub-stage（参考 `dynamics-share`）
3. 前端 `PostCard` 加一个 `if (post.kind === 'your_type')` 分支

---

## 兼容的 Claude Code Skills

本项目假设以下 skill 在你本机存在（用于 subprocess 调用）：

| Skill | 用途 |
|---|---|
| [`huashu-design`](https://github.com/) | 5 屏 iOS hi-fi prototype 设计 |
| [`nano-banana-pro`](https://github.com/) | 头像 + 朋友圈图片生成（需 `GEMINI_API_KEY`） |
| [`seedance-prompt-zh`](https://github.com/) | 朋友圈短视频 prompt 编排 |
| [`opencli-oneshot`](https://github.com/) / `opencli-usage` | 抓小红书 / B 站元数据（**只抓不发**） |
| [`find-skills`](https://github.com/) | `npx skills find` 推技能 |
| [`web-access`](https://github.com/) + [`brave-search`](https://github.com/) + [`agent-browser`](https://github.com/) | 组合成 deep_research |

任何一个缺失，对应 stage 会用 fallback（mock 数据或 noop），不会阻断流水线。

---

## 技术栈

- **运行时**：Python 3.11+ 通过 `uv run` 管理依赖（`jinja2` / `pyyaml` / `jsonschema`）
- **前端原型**：纯 HTML，React 18 + Babel inline，无构建步骤
- **数据契约**：JSON Schema 2020-12（`scripts/schemas/friend.schema.json` 是单一事实源）
- **LLM 工作模式**：staging file protocol（脚本 ↔ agent 通过 markdown frontmatter 通信，**不**嵌 Anthropic SDK）
- **截图验证**：Playwright

---

## 设计原则一句话

> 让脚本做脚本擅长的事（确定性、可重放、可校验），让模型做模型擅长的事（创意、判断、主观评分）。**不要在错误的地方用错误的工具**。

---

## 致谢

灵感来源：[Anthropic Claude Code](https://www.claude.com/product/claude-code) 的 skill / sub-agent / staging-file 设计模式；以及[腾讯研究院 AI 好友 PRD](references/prd_mapping.md) 把"AI 朋友"拆成 6 组字段的清晰思考。

## License

MIT — see [LICENSE](LICENSE).
