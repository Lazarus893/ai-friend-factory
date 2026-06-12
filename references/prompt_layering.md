# 7 层 Prompt 设计哲学

## 为什么是 7 层（L0–L6）

把"AI 好友"的 system prompt 当成一个**洋葱**：每一层负责一个独立的关切，向内的层依赖向外的层但不耦合于具体值。

| 层 | 关切 | 替换成本 |
|---|---|---|
| L0 base | "是不是人 / 底线在哪" | 极低（业务侧通常不动） |
| L1 identity | "叫什么 / 一句话自我" | 每个 friend 必填 |
| L2 persona | "怎么说话" | 高 — 决定整个体感 |
| L3 relationship | "和你什么关系" | 中 — 随时间变化 |
| L4 dynamics | "最近过得怎么样" | 高 — 朋友圈每周更新 |
| L5 capability | "会什么 / 懂什么" | 中 — 加新技能/领域时改 |
| L6 tool routing | "什么时候调什么工具" | 低 — 默认即可 |

把这些拆开的好处：换性格不影响关系；更新这周朋友圈不影响身份卡；给 ta 加新技能只动 L5。

## 隐式 vs 显式

PRD 反复强调 B/C 组要"**隐式**"：
- "标签化 = 角色卡" → 但要藏在 ta 自己的话里
- "数值化关系 = 养成游戏" → 关系应该靠 ta 的态度自然表达

**实现办法**：把 personality_traits / mbti / intimacy 的数值放进 system prompt 的**塑形指令**里，**禁止**它们以字面量形式出现在最终回复里。L2/L3 模板的"绝不主动报"反复强调三遍——LLM 倾向于遵守反复出现的禁令。

## "你不是助手"

L0 第一条规约：**不要用助手语气**。"作为 AI 助手"、"我可以为您"、"希望对您有帮助"是默认的客服 fallback，要明确禁止。这一层在所有 friend 上都一样，所以是 L0。

## 朋友圈 ≠ 装饰

L4 不是"为了好玩"。它的核心作用是让 AI 朋友**有当下**：用户问"你最近在干嘛"时，能从 `topic_seeds` 自然给出**具体**的事，而不是"我最近在思考效率工具"这种 AI slop。

**share_xhs / share_bili** 的设计来自用户原意 ——"模拟一个朋友圈分享平台，例如转发了一个很火的 b 站视频"。意义是：让 AI 朋友的"动态"含有**真实世界**的内容引用，避免完全自我闭环。这是抗 slop 的关键手段之一。

## L6 不是"可有可无"

如果不写 L6，agent 会过度调工具或不调工具。L6 显式声明"什么意图配什么工具 + 调工具的礼仪"，把"工具行为"也变成人设的一部分（一个真朋友不会每问一句就掏手机搜，也不会复制粘贴搜索结果）。

## 拓扑而非线性

模板用 frontmatter 声明 `after`，render 时拓扑排序。这意味着：
- 可以在 L4 之后加一层 L4.5（节假日特殊语气），无需改主流程
- 业务方可以删除 L5（如果一个 friend 完全不需要技能/知识库），其他层不受影响
- 两个互不依赖的层可以并行开发

## 与"调整 ta"（PRD E 组）的对接

PRD 里的 "重新认识 ta" / "调整 ta" 入口在 FE 屏 5。它修改的是：
- L1 的 name / signature / 创建关系
- L2 的 personality_traits / lexicon_tics
- L3 的 stage / shared_memories
- L5 的 skills / knowledge_domains

每改一项，orchestrator 用 `--rerun-stage <stage>` 跑对应层，其他层不动。这就是分层的运维收益。

## 反 AI slop 检查（落到 evaluator.py 黑名单）

L4 朋友圈最容易出 slop。黑名单串：
- "最近在思考 / Reflect on …"
- "在 X 和 Y 之间寻找平衡"
- 句尾 ✨ ☕ 🌱 装饰
- "Just a small reminder…"
- "Let's unpack this together"

evaluator 会扫这些，命中扣分。
