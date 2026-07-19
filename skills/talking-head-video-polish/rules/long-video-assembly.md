# 长篇动效装配规则

目标：把 Remotion 的 `Series` / `Sequence` 思维吸收到长视频和多段口播装配里，让长视频不是一条硬写到底的时间线，而是由可复用章节和组件串起来。

## 使用场景

- 1 分钟以上的口播、录屏、课程切片、复盘视频。
- 有多个章节、多个 B-roll、多个信息卡、多个字幕样式状态。
- 用户希望“越用越沉淀”，需要把一次视频的经验变成模板。

## Master Timeline

长视频先写 Master Timeline，不直接进入渲染：

```text
chapter_id:
start:
end:
duration:
主信息功能:
人物布局: main / split-left / split-right / pip-lower-left / pip-lower-right / zoomed / cropped
字幕策略: normal / bilingual / hidden / card-replaces-caption
组件:
素材:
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

## 装配约束

- 章节之间可以轻微重叠，但重叠必须服务转场，不得造成字幕或人物双影。
- 人物视频和原始音轨默认保持一条连续主轨；UI、字幕、B-roll 是覆盖层。
- 同一语义段内，人物位置保持稳定。不要按每句字幕反复右推/回正。
- 大结构按章节在人物主画面、全屏大字、半屏解释和全屏证据之间切换；小结构在同一布局内用 `1/2/3/4` 或一句一条逐项出现。
- `EditorialChapter` 必须先给出完整可读 hero frame，再允许推进、放大、裁切或清场。
- B-roll 只在补充理解时出现；如果 B-roll 与口播信息无关，宁可删掉。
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
