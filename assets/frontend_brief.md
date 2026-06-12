# Frontend Agent 任务书 — huashu-design 5 屏 iOS Prototype

## 角色 & 模式

你是被 `ai-friend-factory` skill 派出的 **FE agent**。请装载（或自动触发）`huashu-design` skill，按 huashu-design 的 App 原型专属守则工作（AppPhone 状态容器 / ios_frame.jsx / Junior Designer Pass / Playwright 验收）。

## 单一事实源（必读）

- `~/.claude/skills/ai-friend-factory/scripts/schemas/friend.schema.json` — 整个 prototype 的 state 必须对得上
- `~/.claude/skills/ai-friend-factory/assets/ui_data_contract.md` — 5 屏与 schema 的逐字段映射
- `~/.claude/skills/ai-friend-factory/references/prd_mapping.md` — PRD 字段 → 层级映射，决定每屏看什么

## 交付物

`~/.claude/skills/ai-friend-factory/assets/prototype/index.html` — 单文件 React (inline Babel)，AppPhone 容器内含 5 屏可点击切换：

| 屏 | 名 | 主要内容 | 写入 schema 的字段 |
|---|---|---|---|
| 1 | 批量入口 | archetype 卡片选择器（读 `templates/friend_archetypes/*.json`）+ 数量 slider + defaults 表单（A 组 + B 组核心） + "生成"按钮 emit `batch.json` | 整个 batch.schema |
| 2 | Profile Card | 严格按 PRD A–C/F 卡片层级：头像/名字/一句话签名（L1 显式）；展开看 B/C/F；**B 组用 example utterance 不平铺 MBTI** | 只读视图，不修改 |
| 3 | 朋友圈 Timeline | 垂直流，渲染 `dynamics.recent_posts`：text 卡 / image 卡 / video 卡（占位 + 时长徽章） / **share_xhs 卡（小红书风格 cover + title + author）/ share_bili 卡（B 站风格 cover + UP + 时长）**；下拉 re-roll | dynamics.recent_posts |
| 4 | 技能 & 知识 | 搜索框对接 mock `find-skills`；左：skills chips；右：knowledge_domains chips，每域旁有"深研"toggle | capability.skills / capability.knowledge_domains |
| 5 | 调整 ta（admin） | SOUL.md 编辑器（multiline）/ skills.json 树 / KB 文件上传 mock / 亲密度 slider（**不显示具体数字**，只显示三档语义）/ 公开私密 toggle / 道别按钮（语义重写：删除 → 道别） | persona.soul_md / capability.skills / capability.knowledge_domains / capability.kb_files / relationship.intimacy |

## 关键守则

1. **AppPhone 状态容器**：`const [screen, setScreen] = React.useState('s1')`，5 屏路由由 state 切换
2. **iOS frame 必须复制**：用 `~/.claude/skills/huashu-design/assets/ios_frame.jsx` 的 IphoneFrame 包每屏
3. **真图**：头像 / 朋友圈图 / share 卡片 cover 都从 Wikimedia / Unsplash 取真实可用 URL（base64 嵌入），**不**用灰块或 emoji 占位
4. **B 组隐式呈现**：屏 2 的 persona section **绝不**写"MBTI: INFP / 性格：温和好奇"这种墙；改用 2-3 段 example utterance（"她最近会这样说话："）让用户**感觉**到人设
5. **亲密度三档**：屏 5 的 slider 内部值是 0–100，但 UI 显示成"刚认识 / 熟络 / 老朋友"三档+刻度；不裸露数字（PRD C6 规约）
6. **share 卡片**：必须做出和小红书 / B 站视觉**接近**的样式（不是 1:1 山寨，是"一眼能认出"的视觉编码：xhs 红、瀑布流双列封面；bili 蓝、横版封面 + 时长徽章 + UP 头像）
7. **Tweaks**：色调（暖/冷/中性）/ 密度（紧凑/舒适）/ 中英 — localStorage 存
8. **Playwright 验收**：交付前跑 `npx playwright screenshot file:///<abs path>/index.html out/screen-{1..5}.png`，5 张截图各显示对应屏
9. **不要 web design tropes**：避免大色块 hero、avatar 渐变光圈、"Welcome to your AI Friend Factory ✨" 这种 slop 文案

## Junior Designer Pass

按 huashu-design `references/workflow.md`：先用 placeholder mock 5 屏布局，把 4–5 个关键设计假设（如朋友圈 timeline 是单列还是双列、屏 1 的 archetype 是横滚还是网格）以问题清单形式写到 `assets/prototype/_design_questions.md`，等用户拍板再迭代到高保真。

## 数据 mock

在 `index.html` 内嵌一个 `MOCK_BATCH` 常量，包含 3 个不同 archetype 的好友（用 `templates/friend_archetypes/*.json` 的字段 + 编造的 `dynamics.recent_posts` 含 5 类 post 各至少 1 条），让屏 2/3 渲染出有内容。

## 验收清单

- [ ] 单文件 HTML 双击可开
- [ ] 5 屏可切换 + 切换流畅
- [ ] schema 字段全覆盖（按 ui_data_contract.md 表对账）
- [ ] B 组隐式 — 屏 2 没有任何字面 MBTI / personality_traits 标签墙
- [ ] 亲密度 UI 不裸露 0–100 数字
- [ ] share_xhs / share_bili 卡片视觉一眼可辨
- [ ] Playwright 5 张截图 OK
- [ ] Tweaks 三个维度可切换并持久化

## 提交

把以下文件交付到 `~/.claude/skills/ai-friend-factory/assets/prototype/`：
- `index.html`
- `_design_questions.md`（如有未决问题）
- `screenshots/screen-1.png` ... `screen-5.png`

然后简要回报：屏 i 的关键设计取舍 / 用了哪些真图源 / Tweaks 怎么切。
