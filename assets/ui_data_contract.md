# UI ↔ Schema 数据契约

前端每屏读写哪些 schema 字段。**任何字段都必须 round-trip schema-valid**。

## 屏 1 — 批量入口（写 batch.json）

| UI 控件 | schema 字段 | 备注 |
|---|---|---|
| Archetype 卡片选择器 | `friends[].archetype` | 5 选 1 |
| 数量 slider | `friends.length` | 1–10 |
| 名字模板（可选） | `defaults.name` | 留空则 agent 自取 |
| 创建者输入 | `global_creator` | 公共字段 |
| 朋友圈周数 | `moments.weeks_to_generate` | default 2 |
| 模态权重 4 个 slider | `moments.modality_weights.{text,image,video,share}` | 和必须 = 1 |
| 知识领域研究上限 | `research.urls_per_domain` | default 8 |
| "生成"按钮 | (action) | 写 `batch.json` 触发 BE |

## 屏 2 — Profile Card（只读）

| 卡片区域 | schema 字段 | 隐式规则 |
|---|---|---|
| 头像 | `avatar`（path） | nano-banana-pro 出 |
| 名字 | `name` | 显式 |
| 签名 | `signature` | 第一人称 |
| "是 XX 介绍来的" | `creator` | A6 规约 |
| 关系阶段徽章 | `relationship.stage` | 三档之一 |
| 活跃的派 chip | `relationship.shared_pais` | C4 |
| 一句话特长 | （从 `capability.skills[0]` 抽） | F 组合 |
| **persona 区** | `persona.*` | **隐式**：渲染 2-3 条 example utterance，**不**显示 traits/MBTI 字面 |
| 共同记忆 | `relationship.shared_memories` | 列出，**不强调数量** |
| 共同好友 N | `relationship.mutual_friends.length` | 仅数字 |

**禁止**显示：`id`, `intimacy` 数字, `mbti` / `zodiac` 字面（除非用户在屏 5 显式打开"显示")，`soul_md`，`personality_traits` 字面。

## 屏 3 — 朋友圈 Timeline

读 `dynamics.recent_posts[]`，按 `posted_at` 倒序。每条 post 渲染：

| post.kind | 卡片样式 |
|---|---|
| `text` | 纯文本气泡 + posted_at + 评论/点赞图标（装饰） |
| `image` | 1–9 张图网格 + text 题注 + posted_at |
| `video` | 视频占位（`media_path` 显示文件名 + 时长徽章 "0:06"） + 文字 |
| `share_xhs` | 小红书风格卡片：左封面 + 右标题/作者；底部"小红书 · @作者" |
| `share_bili` | B 站风格卡片：横版封面 + 时长徽章 + 标题 + UP 头像 |

**share 卡片的封面/标题/作者全部来自 `post.shared.{cover,title,author,url}`**，是 BE `gen_share.py` 调 opencli 抓回的真实数据。在 prototype 里用 mock 数据但格式必须对得上。

下拉 re-roll：触发"按当前 modality_weights 重新生成 N 条"（mock 中只是打乱顺序）。

## 屏 4 — 技能 & 知识选择器

| UI | schema 字段 | 备注 |
|---|---|---|
| 搜索框 | (in-memory state) | 输入 query 调 mock find-skills |
| 候选 chips | `capability.skills` | 多选添加 |
| 已选 skills 列表 | `capability.skills` | 可删 |
| 知识领域 input | `capability.knowledge_domains[].name` | 自由文本 |
| seed query input | `capability.knowledge_domains[].seed_query` | 可选 |
| 深研 toggle | `capability.knowledge_domains[].deep_research` | 默认 true |
| 检索源多选 | `capability.retrieval_sources` | enum 4 选 N |

## 屏 5 — 调整 ta（admin）

| UI | schema 字段 | 备注 |
|---|---|---|
| SOUL.md 编辑器（textarea） | `persona.soul_md` | multiline |
| 名字 / 签名 编辑 | `name` / `signature` | A 组 |
| 头像重生成按钮 | `avatar` | 触发 nano-banana-pro |
| skills.json 树（折叠） | `capability.skills` | 工程视图 |
| KB 文件上传 mock | `capability.kb_files` | 文件名列表 |
| 亲密度 slider | `relationship.intimacy` | **UI 显示三档语义 + 刻度，不裸露数字** |
| 公开 / 私密 toggle | `_meta.is_public` (额外字段，不在 schema) | 仅 FE 状态 |
| 道别按钮 | (action) | "删除"语义重写为"和 ta 道别" |
| 重新认识 ta 按钮 | (action) | 触发 BE `--rerun-stage persona` |

## 全局：Tweaks

localStorage key：`aff_tweaks`。三个维度：

```ts
type Tweaks = {
  tone: '暖' | '冷' | '中性';   // 改 CSS theme
  density: '紧凑' | '舒适';      // 改间距
  lang: 'zh' | 'en';
};
```

## 验证

prototype 加载时跑 `validate(state, friend.schema)` (用一个 mini ajv inline 实现或手写最低限校验)；任何屏的写操作都要 round-trip 通过校验。出错时在屏底显示一条红 toast。
