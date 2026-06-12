# Design Questions · AI Friend Factory Prototype

> Junior Designer Pass — 以下是开工前的 5 个关键设计假设，已按任务书 "自决" 原则取最合理默认值，标注待拍板项。

---

## Q1：朋友圈 Timeline 是单列还是双列？

**决策**：**单列**（仿微信朋友圈）

**理由**：
- 5 种卡片类型（text/image/video/share_xhs/share_bili）形态差异大，强制双列会让宽度不一致的卡片互相打架
- share_bili 横版封面（16:9）在双列里宽度只有约 160px，时长徽章/标题都会被压缩
- 微信朋友圈单列已是用户认知定势；双列是小红书的语言，在"朋友圈"语境里会让用户迷失

**待拍板**：如果想强化"内容平台感"而非"社交感"，可以考虑 image 类和 share_xhs 类做双列，text/video 仍单列。

---

## Q2：Archetype 选择器：横滚还是网格？

**决策**：**横向滚动卡片** (5 cards in a row, scroll horizontally)

**理由**：
- 5 个 archetype，在 393px 宽度内做 2×3 网格要么图标太小，要么溢出
- 横滚让每张卡有足够空间展示 archetype 名、典型语句片段、视觉 tone 色块
- 移动端横滚是原生手势，比网格更有流动感

**待拍板**：如果后续 archetype 增加到 8–10 个，横滚更有扩展性；但如果需要一屏全览对比，网格更合适。

---

## Q3：亲密度刻度：三段 segmented control vs 连续 slider？

**决策**：**Segmented Control（三格选择器）** — 但内部 state 仍是 0-100 integer

**理由**：
- 连续 slider 对于只有 3 个语义档的亲密度来说，中间值没有意义且容易让用户误以为数字会被展示
- Segmented control（刚认识 · 熟络 · 老朋友）完全消除数字暴露风险
- 三格 UI 每格对应内部值：刚认识=20，熟络=60，老朋友=90（不裸露，仅内部映射）
- 用颜色渐变（浅→深的 accent color）暗示"亲密度增加"的方向

**待拍板**：如果产品实际需要精细调节（如 intimacy 每 10 分一档影响行为），可以换回连续 slider，但 label 只显示"更疏远 · 更亲密"两极，不显示数字。

---

## Q4：屏 1 的 Defaults 表单深度：显示哪些字段？

**决策**：仅显示 **5 个最核心字段**（防信息过载）

| 字段 | 控件 | 默认值 |
|------|------|--------|
| `global_creator` | text input | 留空（hint: "你的名字/昵称"）|
| `defaults.name` | text input | 留空（hint: "留空则 AI 自取"）|
| `moments.weeks_to_generate` | stepper +/- | 2 |
| 4 modality sliders | compact sliders (和=1 self-normalizing) | text 50% / image 30% / video 15% / share 5% |
| `research.urls_per_domain` | stepper +/- | 8 |

**待拍板**：`tokens_per_domain`（30000 默认）是否需要暴露给普通用户？目前隐藏，仅在高级设置里可见。

---

## Q5：屏 5 的 SOUL.md 编辑器：显示格式化 Markdown 还是原始文本？

**决策**：**原始文本 textarea**（等宽字体），不做 Markdown 渲染

**理由**：
- soul_md 是"给 AI 看的 hard rules"，工程感 textarea 反而传达了"这是系统配置"的正确心理模型
- 做 Markdown 渲染会误导用户以为这是给人看的文档，可能导致格式污染
- PRD B4 说 soul_md 是 "hidden from C-end UI"，所以这个界面本身就是 admin 视图

**待拍板**：如果目标用户是非技术用户，可以做成 "Rules 列表"（每条一行，加减号管理），避免面对 textarea 的压迫感。

---

## 补充 · Schema 观察（不修改 schema，记录此处供后续处理）

1. `Post` 中 `media_path` 对 `image` 类型来说是单个 string，但 UI 支持最多 9 张图（微信朋友圈常见）。schema 目前只有一个 `media_path` 字段。建议 BE 阶段将 `image` 类型的 `media_path` 改为 `media_paths: string[]`。

2. `share_xhs` / `share_bili` 的 `shared.cover` 字段：在原型中用的是直接 URL（Unsplash），但 BE 的 `gen_share.py` 抓回来的应该是 base64 或本地 path。前端需要知道如何 resolve 这个路径。

3. `capability.retrieval_sources` 的 enum 4 个值里没有 `agent-browser`？实际 schema 里有，但 BE 文档没有对齐。已保留在原型里，待确认。

4. `_meta.is_public` 在 schema 中不存在（schema 有 `additionalProperties: false`），需要 BE 补充或改为 FE-only 状态。原型中作为纯 FE local state 处理，不写入 schema。
