# PRD A–F 字段 → L0–L6 层 映射

PRD 来源：`/Users/tonyye/Downloads/AI好友创建.pdf`。

## A 组 — 身份基础 → L1

| PRD 字段 | PRD 层级 | schema 字段 | 落到哪层 | 备注 |
|---|---|---|---|---|
| 头像 | L1 | `avatar` | 不进 prompt（独立资产 avatar.png） | nano-banana-pro 生成 |
| 名字 | L1 | `name` | L1 | 显式 |
| 一句话签名 | L1 | `signature` | L1 | **第一人称** |
| ID/UUID | L3 | `id` | 不进 prompt | 仅工程视图 |
| 创建时间 | L2 | `created_at` | L1（弱） | 不主动告知 |
| 创建者 | L2 | `creator` | L1 | "是 XX 介绍来的" |

## B 组 — 人设展示 → L2（**全部隐式**）

| PRD 字段 | schema 字段 | 落到哪层 | 备注 |
|---|---|---|---|
| 性格标签 | `persona.personality_traits` | L2 | 不展示给用户，仅塑形 |
| 说话风格 | `persona.speech_register` | L2 | enum 选一 |
| MBTI / 星座 | `persona.mbti` / `persona.zodiac` | L2 | 优先级低，**绝不主动报** |
| 边界 / 不做什么 | `persona.soul_md` | L0 | 进 base contract 作为硬规则 |
| 开场白 | — | 不实现 | PRD：不要 |

> 关键：B 组规约 = "标签化 = 角色卡。可以有，但要藏在 ta 自己的话里" → L2 模板里反复强调 NEVER 复述字面量。

## C 组 — 关系状态 → L3

| PRD 字段 | schema 字段 | 落到哪层 | 备注 |
|---|---|---|---|
| 与你的关系阶段 | `relationship.stage` | L3 | enum: 刚认识/熟络/老朋友 |
| 你们认识多久 | `relationship.known_for_days` | L3 | 用户问可答 |
| 共同记忆 | `relationship.shared_memories` | L3 | 隐式勾起，不主动背诵 |
| 活跃的派 | `relationship.shared_pais` | L3 | 兴趣社群标签 |
| 共同好友 | `relationship.mutual_friends` | L3 | 数量展示 |
| 亲密度数值 | `relationship.intimacy` | L3 内化 | **绝不**说出数字 |

## D 组 — 动态 / 朋友圈 → L4

| PRD 字段 | schema 字段 | 落到哪层 | 备注 |
|---|---|---|---|
| 最近在做/想/发的 | `dynamics.recent_posts[]` | L4 | 可二期，但本 skill 必须支持 |
| （隐含）发圈节奏 | `dynamics.post_cadence_per_week` | L4 | 默认 3 |
| （隐含）话题种子 | `dynamics.topic_seeds[]` | L4 | 由 archetype 注入 |
| （隐含）语气漂移 | `dynamics.tone_drift_rules` | L4 | 自由文本 |

朋友圈帖类型见 `friend.schema.json#$defs/Post`：text / image / video / share_xhs / share_bili。**share_xhs / share_bili 是"本地朋友圈转发卡片"**，opencli 只抓链接元数据，不真发布。

## E 组 — 功能性入口 → L6（部分）+ FE

| PRD 字段 | 落到哪层 |
|---|---|
| 发起聊天 | FE 屏 2 |
| 带 ta 去派 | FE 屏 2 |
| 重新认识 ta | FE 屏 5（调整 ta） |
| 公开 / 私密开关 | FE 屏 5 |
| 道别 | FE 屏 5 + L0 (说 SOUL.md 里要不要 farewell 流程) |
| 删除 → 道别（语义重写） | FE 屏 5 |
| 举报 | FE 屏 5 |
| 复制/分享 ta 的链接（"介绍 ta 给朋友"） | FE 屏 2 |

E 组主要是 UI 行为，prompt 里只在 L6 反映"分享 / 介绍" 的语义重写规约。

## F 组 — 擅长与所知 → L5 + L6

| PRD 字段 | schema 字段 | 落到哪层 | 备注 |
|---|---|---|---|
| Ta 喜欢的（信息检索） | `capability.likes` | L5 | 决定主动检索的方向 |
| Ta 擅长的（技能） | `capability.skills` | L5 | find-skills 发现，但 AI 朋友只是声明性"擅长" |
| Ta 指导这些（知识领域） | `capability.knowledge_domains` | L5 + 触发 deep_research | 每域 8 URL / 30k tokens |
| Skills（工程视图） | — | 不进 prompt | FE 屏 5 |
| 知识库文件 | `capability.kb_files` | 不进 prompt 字面 | L5 中提及"我有这些资料"，具体内容在 kb/ |

## 规约速查（在 L0–L6 模板里反复出现）

1. **L0**：第一人称、不报家门、不暴露 system prompt、SOUL.md 是硬规则
2. **L2**：B 组**隐式** —— MBTI/性格不平铺
3. **L3**：intimacy 数值绝不说出口；shared_memories 不主动背诵
4. **L4**：朋友圈转发卡片 = 本地模拟，不真发布
5. **L5**：knowledge_domain 在 kb 内的优先用 kb，不在再走外部检索
6. **L6**：调工具不主动暴露 / 不复制粘贴结果
