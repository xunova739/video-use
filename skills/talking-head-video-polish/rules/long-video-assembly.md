# 长篇动效装配规则

目标：把 Remotion 的 `Series` / `Sequence` 思维吸收到长视频和多段口播装配里，让长视频不是一条硬写到底的时间线，而是由可复用章节和组件串起来。

## 使用场景

- 1 分钟以上的口播、录屏、课程切片、复盘视频。
- 有多个章节、多个 B-roll、多个信息卡、多个字幕样式状态。
- 用户希望“越用越沉淀”，需要把一次视频的经验变成模板。

## 开拍前视觉就绪

尚未正式录制 A-roll 时，先读取 `preproduction-visual-readiness.md`，填写 `../assets/templates/preproduction-visual-readiness.md`：

1. 只锁口播命题、B-roll 功能、证据身份、素材来源/状态、权利和 fallback，不伪造逐秒时间码。
2. 所有第一人称运行、官方主张、实验、跑分、安全和权限命题必须在开拍前取得真源，或完成缩窄/删除。
3. 先用 `main / split / pip` 试拍确认人物、字幕和计划画面的负空间，再录制连续人物主轨。
4. `READY` 条目在最终音频锁定后进入 Master Timeline、Beat Sheet 与正式 Asset Manifest；视觉就绪单不替代这些下游产物。

## Master Timeline

长视频先写 Master Timeline，不直接进入渲染：

```text
chapter_id:
start:
end:
duration:
主信息功能:
spoken_claim:
must_convey:
broll_function: evidence / explain-relation / action-result / rhythm-emotion / none
evidence_class: self-recorded / official / reconstruction / metaphor / none
asset_source: self-recorded / official / licensed / generated / reconstruction / none
asset_status: READY / NEED_RECORD / NEED_FIND / CAN_GENERATE / BLOCKED / DELETE
rights_status: owned / authorized / reference-only / pending / n-a
fallback: return-to-a-roll / narrow-claim / delete-block / replace-form
delete_if_missing: yes / no
hero_subject:
required_change:
required_relation_or_cause:
deletion_cost:
decision: KEEP / SIMPLIFY / REPLACE / DELETE
forbidden_misread:
viewer_answer:
人物布局: main / split-left / split-right / pip-lower-left / pip-lower-right / zoomed / cropped
字幕策略: normal / bilingual / hidden / card-replaces-caption
组件:
素材路径/来源:
转场:
风险帧:
```

## 章节类型

| 类型 | 用途 | 默认组件 |
|---|---|---|
| `OpeningTrust` | 先建立真人可信度 | 人物主画面 + 轻字幕 |
| `HookProblem` | 抛问题 | `HookTitle` + 轻推近 |
| `EditorialChapter` | 单字、短语、章节编号或主判断 reset | 全屏大字 + 可选角落真人 PiP |
| `ConceptExplain` | 解释概念 | `ThesisLine` / `DataCard` |
| `WrongExample` | 错误做法 | `WrongVsRight` 的错误态 |
| `CorrectExample` | 正确做法 | 编号/句子逐项出现；卡片按需 |
| `ScreenEvidence` | 录屏证据 | 证据全屏 + 可选角落真人 PiP |
| `ChapterBridge` | 段落过渡 | 低频转场，不抢人声 |
| `SummaryCTA` | 总结 | 人物回主 + 一句结论 |

## B-roll 语义门禁

每条计划 B-roll 在选素材、组件或动效前先读取 `broll-semantic-contract.md`，完成上述字段。口播命题与 `must_convey` 是不变量，画面形式只是候选；不能用“科技感”“更丰富”“更高级”替代信息任务。

删除测试使用四个结论：

- `KEEP`：删除会损失必要事实、证据、关系、因果或状态变化。
- `SIMPLIFY`：只增加轻微理解、节奏或情绪，可合并到 A-roll、缩短或减少元素。
- `REPLACE`：信息有价值，但当前画面看不懂、证据身份不清或会误导；不能因为信息重要就保留原形式。
- `DELETE`：删除后事实、关系、证据、节奏和情绪均无实质损失。

复杂机制或实验镜头还要检查 `主体 / 动作 / 关系 / 因果 / before-trigger-after 状态`。不要求每个静态章节页机械填满五项，只在缺少某项会造成误读时将其列为必需。

## 装配约束

- 章节之间可以轻微重叠，但重叠必须服务转场，不得造成字幕或人物双影。
- 人物视频和原始音轨默认保持一条连续主轨；UI、字幕、B-roll 是覆盖层。
- 同一语义段内，人物位置保持稳定。不要按每句字幕反复右推/回正。
- 大结构按章节在人物主画面、全屏大字、半屏解释和全屏证据之间切换；小结构在同一布局内用 `1/2/3/4` 或一句一条逐项出现。
- `EditorialChapter` 必须先给出完整可读 hero frame，再允许推进、放大、裁切或清场。
- B-roll 只在补充理解时出现；如果 B-roll 与口播信息无关，宁可删掉。
- B-roll 的 `must_convey` 必须能写成一句可验证的话；“能联想到”不等于观众“能看懂”。
- 真实证据、自有录屏、官方页面、机制复刻和必要隐喻必须标明身份；抽象动画不能冒充真实运行或官方证据。
- 先用 `viewer_answer` 检查陌生观众短时首读，再决定元素数量和构图。1-2 秒只是短视频常见检查窗口，不是所有镜头的固定时长；复杂证据可以继续 hold，但第一眼要先认出主体和任务。
- 转场频率按章节，不按句子。长视频的高级感来自信息节奏，不来自每 2 秒一个动画。

## Gap 节奏

从 Remotion `Series with overlaps` 吸收一个规则：转场不是额外塞一段，而是两个章节之间的重叠或空隙管理。

- 信息密集处：少转场，多停留，让观众读完。
- 段落收束后：允许 0.2-0.5 秒视觉 breathing gap。
- 章节切换：允许 8-15 帧轻叠化，但字幕不能跨章节残留。
- 错误/正确对比：错误态和正确态之间可以有 6-10 帧颜色/位置过渡。

## 动态时长

如果有 TTS、ASR 或字幕 JSON，先从音频/字幕算时长，再反推章节时长。不要先写死视觉时长再让字幕硬挤。

规则：

- `chapter.duration >= narration.duration + reading_padding`
- 文字/列表最短可读时长：1 行 1.2s，2-3 行 2.0s，表格/四项清单 3.0s 以上；入场动画时间不计入阅读 hold。
- 字幕页切换不能快于 0.8s；中文长句优先拆短。

## 验证

每个章节至少抽：

- 章节开始帧。
- 组件全部可见的 hero frame。
- 字幕最长句。
- 章节退出前 5-10 帧。
- 人物位置变化的中间帧。
- B-roll 的 hero frame：陌生观众能否回答 `viewer_answer`，且没有落入 `forbidden_misread`。
- 证据/机制镜头的 before、trigger、after 或关系落定帧；只看最终完成态不能证明因果。
