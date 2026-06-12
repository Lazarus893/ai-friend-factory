# Staging 通信协议（脚本 ↔ Agent）

`scripts/staging/` 在 orchestrator 跑批时**不是**存放代码的地方，而是 orchestrator 在每个 friend 的 `out/<friend_id>/staging/` 目录下创建的临时文件区。本目录仅放协议文档。

## 工作循环

1. orchestrator 跑到一个需要 LLM 思考的 stage（见 plan §6.3），跑完所有确定性步骤（CLI / 渲染 / schema 校验）后：
2. 写 `out/<friend_id>/staging/<stage>.task.md` —— 给 agent 的任务书
3. orchestrator 退出（exit code 0 + 在 stdout 提示 "STAGING_PENDING: <stage>"）
4. **agent**（即装载 ai-friend-factory 的当前 Claude）读取 task.md → 思考 → 写 `out/<friend_id>/staging/<stage>.out.md`
5. agent 重新运行 `orchestrator.py --resume`：脚本检测到 out.md → 解析 frontmatter → 合并进 `FriendSpec` → schema 校验 → 标记 stage done → 进入下一 stage

## task.md 格式（脚本写）

```markdown
---
friend_id: f001
stage: persona
schema_keys_to_fill:
  - persona.personality_traits
  - persona.speech_register
  - persona.lexicon_tics
template_to_render: templates/layers/L2_persona_shape.md.tmpl
out_path: out/f001/staging/persona.out.md
---

# Stage: persona — 给 f001 塑形

## Friend so far
<inline JSON dump of FriendSpec at this stage>

## L0 + L1 已渲染
<inline rendered>

## 你要做的
1. 出 personality_traits（3–5 条，**隐式**特征，不可平铺标签）
2. 选 speech_register（书面/口语/俏皮/沉静/学术）
3. 出 lexicon_tics（≤5 条口头禅）
4. 把上面 3 项填进 frontmatter，再用模板生成 L2 渲染版本

## 约束
- PRD B 组：人设隐式，不允许 MBTI 字面量出现在 system prompt
- speech_register 必须是 enum 之一
```

## out.md 格式（agent 写）

```markdown
---
schema_patch:
  persona:
    personality_traits: ["容易被旧物打动", "对小动物天然温柔", "会先听完再说"]
    speech_register: 沉静
    lexicon_tics: ["……是这样吗", "嗯", "我刚刚在想"]
rendered_layer: L2
---

# L2 (rendered)

<被填充好的 L2 模板正文>
```

orchestrator 解析步骤：
1. yaml.safe_load(frontmatter)
2. `friend_spec.deep_update(frontmatter['schema_patch'])`
3. `jsonschema.validate(friend_spec, friend.schema)` —— 失败则报错，让 agent 重写
4. `body` 落到 `out/<friend_id>/layers/<rendered_layer>.md`
5. 标记 stage 完成于 `.state.json`

## 命名约定

| stage | task.md 文件 | out.md 文件 |
|---|---|---|
| identity | `identity.task.md` | `identity.out.md` |
| persona | `persona.task.md` | `persona.out.md` |
| relationship | `relationship.task.md` | `relationship.out.md` |
| dynamics-text | `dynamics-text.task.md` | `dynamics-text.out.md` |
| dynamics-image | `dynamics-image.task.md` | `dynamics-image.out.md` |
| dynamics-video | `dynamics-video.task.md` | `dynamics-video.out.md` |
| dynamics-share | `dynamics-share.task.md` | `dynamics-share.out.md` |
| capability | `capability.task.md` | `capability.out.md` |
| knowledge | `knowledge-<domain>.task.md` | `knowledge-<domain>.out.md` |
| tools | `tools.task.md` | `tools.out.md` |
| eval | `eval.task.md` | `eval.out.md` |

## 错误处理

- agent 写的 out.md frontmatter 校验失败 → orchestrator 把错误信息追加到 task.md 末尾 "## Validation errors"，等 agent 重写。
- agent 觉得 task.md 信息不够 → 在 out.md 写 `schema_patch: {}` + body "## Need more context: ..."，orchestrator 把这条 echo 给用户。
