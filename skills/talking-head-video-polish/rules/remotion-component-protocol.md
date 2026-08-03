# Remotion 组件能力吸收协议

目标：吸收 Remotion 的组件复用能力，但默认仍以 HyperFrames / FFmpeg / 本地视频流水线作为成片渲染主链路。不要因为借鉴 React 组件思想，就把普通口播视频改造成 Remotion 项目。

## 适用场景

当用户要求“沉淀 Skill”“以后复用模板”“同类视频越做越好”“组件库”“像 Remotion 一样复用”时，先使用本协议，把视频拆成可复用组件和数据参数。

## 核心原则

- 组件是语义单元，不是技术单元：`HookTitle`、`WrongVsRight`、`BilingualCaption`、`FaceSafeOverlay` 比 `div`、`span`、`Sequence` 更重要。
- 每个组件必须有固定职责、输入参数、时长策略、安全区策略和 QA 检查项。
- 组件协议先用 JSON / 表格表达，再决定落到 HyperFrames HTML、FFmpeg overlay、透明 WebM/ProRes、还是 Remotion TSX。
- 默认不要复制 Remotion 的代码；吸收它的分层思想：Composition、Sequence、props、duration、metadata、caption pages、render checks。

## 组件协议

每个视频组件至少声明：

```json
{
  "component": "WrongVsRight",
  "intentId": "script-04",
  "sourceLine": "这个项目到底要做什么",
  "visualTask": "观众理解项目目标必须先于执行动作",
  "masterTemplate": "workflow",
  "heroMetaphor": "委托单进入执行流水线",
  "chapterPalette": "method-paper",
  "start": 4.2,
  "duration": 3.5,
  "track": "overlay-main",
  "props": {
    "wrong": "直接让 AI 写代码",
    "right": "先把需求讲清楚",
    "emphasis": ["需求", "业务逻辑"]
  },
  "safeArea": {
    "avoid": ["face", "mouth", "hands", "native-subtitle"],
    "anchor": "left-info-zone"
  },
  "motion": {
    "enter": "ui-slide-in",
    "hold": "stable",
    "exit": "soft-fade"
  },
  "framePlan": {
    "setupFrame": 0,
    "firstVisibleFrame": 18,
    "landingFrame": 20,
    "settledFrame": 28,
    "exitStartFrame": 96,
    "lastReadableFrame": 102,
    "endFrame": 105
  },
  "soundPlan": {
    "triggerWord": "需求",
    "visualLandingFrame": 20,
    "sounds": [{"kind": "soft-snap", "leadFrames": 0, "gainDb": -20}],
    "dialoguePriority": true
  },
  "revealPolicy": {
    "mode": "landing-word",
    "landingWords": [
      {"text": "需求", "timeS": 4.8},
      {"text": "业务逻辑", "timeS": 5.7}
    ],
    "futureItemsMounted": false
  },
  "qa": ["text-fit", "face-clear", "caption-not-duplicated"]
}
```

字段最小语义：

- `intentId`：必填、项目内唯一的稳定字符串，连接原稿/画面要求与最终场景。
- `sourceLine`：必填，填写锁定旁白原句、原稿行号或画面要求 ID；不能只写概括后的新文案。
- `visualTask / masterTemplate / heroMetaphor`：语义拼贴或完整动效片必填。先说明观众要理解什么，再选择母版与具象隐喻；连续三个组件不得只复用同一构图换字。
- `chapterPalette`：长片必填。它标识章节级调色域和视觉 reset，不允许每个镜头随机换色，也不允许全片只停留在一个低对比底色。
- `framePlan`：有可见动画的组件必填。至少记录 `setup / firstVisible / landing / settled / exitStart / lastReadable / end`；渐进组件还要在 `states` 中记录各证据帧的 `visibleItems`。
- `soundPlan`：存在 SFX 或章节声音 reset 时必填。声音峰值必须绑定 `visualLandingFrame`，运动声最多提前 1—2 帧；没有明确可见动作时不为了“显得专业”机械加声。
- `revealPolicy`：仅渐进列表和关键词揭示必填；`mode` 只取 `setup / landing-word / hold`，`landingWords` 按显示顺序记录文字与逐词时间，`futureItemsMounted` 必须为 `false`。
- `voiceSource / spokenActions / finalHold`：仅 `OutroCTA` 必填；无 CTA 的普通组件填 `N/A`，不要制造空的 CTA 记录。

## 基础组件库

优先沉淀这些组件：

| 组件 | 用途 | 默认载体 |
|---|---|---|
| `HookTitle` | 开头 3-5 秒钩子 | 大字 / 打字机 |
| `IdentityLowerThird` | 横屏访谈的人物、栏目或主题介绍 | 桌面正中横向编辑条；主标题居中、两侧辅助信息降权 |
| `ChapterWord` | 单字、短语、章节编号或主判断 reset | 全屏编辑大字 + 可选人物 PiP |
| `ThesisLine` | 主论点 / 金句 | 大字逐行 |
| `StagedKeywordPunch` | 铺垫先出、核心数字/关键词到真实起音才冲击揭示 | Hero Type + whoosh/snap/impact |
| `WrongVsRight` | 错误与正确需求对比 | 左侧或空白墙面信息卡 |
| `StepList` | 三步法 / 四字段清单 | 大号编号 + 直接文字逐项出现；每项绑定 landing word，未来项不挂载；芯片/卡片可选 |
| `DataCard` | 数据、指标、结论 | 紧凑卡片 |
| `ScreenshotCallout` | 录屏标注 | 半透明框 / 箭头 / 高亮 |
| `HumanPiP` | 证据或大字场景里保留真人 | 左下/右下连续人物视频 |
| `SplitPersonEvidence` | 半屏真人 + 半屏大字/证据 | 左右分屏舞台 |
| `EffectField` | 全屏大字、流程或动效主舞台 | 不承载人物身份素材 |
| `BilingualCaption` | 中英双语字幕 | 底部字幕功能区 |
| `KaraokeCaption` | 逐词高亮字幕 | 只在节奏型片段使用 |
| `FaceSafeOverlay` | 人物旁边的信息叠层 | 自动避开脸、嘴、手势 |
| `TransparentSticker` | 可复用透明动效贴片 | WebM/ProRes alpha |
| `LongVideoChapter` | 长视频段落装配 | Master timeline |
| `OutroCTA` | 结尾总结 / 引导 | 绑定锁稿或批准原声 CTA；动作只响应真正说出口的词，并保留尾画 hold |
| `SemanticCollageBeat` | 一个主结论 + 一个语义隐喻的知识拼贴镜头 | 主物体、短标题、少量解释层和关键状态帧 |
| `ChapterPaletteReset` | 长片 45—90 秒一次的认知换气 | 背景明度/主色/证据形态重置，保持字体与纹理 DNA |

### 纪录片纸张拼贴组件

以下组件属于 `vox-archival-paper-collage` 可选皮肤，组件只承载行为和结构，颜色、字体、纹理从风格 token 注入：

- `ArchivalPaperStage`：背景纸、颗粒、折痕和安全区的三层舞台。
- `HalftoneCutout`：灰阶半调主体、白色剪纸边和可控红色套印偏移。
- `TornPhotoCard`：无圆角的档案照片、撕边、标签和固定件。
- `RedUnderlineSweep`：在真实关键词词点完成的红线划入。
- `GiantNumberCounter`：事实数字的代码绘制、占位与落地，不把数字交给图片模型。
- `MapPinRoute`：地图图钉、路径和节点的 SVG 动画。
- `StampImpact`：印章式单次冲击，必须绑定可见落点与声音 Cue。
- `ForegroundTearWipe`：由前景纸片遮挡完成的场景切换。

每个新组件在项目日志中保存一份 **Component Receipt**：触发信息功能、输入 props、时间证据、视觉落点、失败降级、抽帧/音频验证和是否值得提升到共享组件。不要用“做出来了”替代复用判断。

`StepList` / `ProgressiveList` 还必须保存铺垫帧、每个 landing word 前一帧、首次可见帧和最终锁合帧。逐帧记录 `visibleItems`：前一帧不得包含新项，首次可见帧必须包含新项。OCR 识别不稳定时可人工复核，但必须写明帧号和可见项，不能只写“看起来正常”。未讲到的项目不能仅靠低透明度、遮罩或移出画面隐藏；它在首次落点前不应挂载为可读内容。

`SemanticCollageBeat` 使用 `references/semantic-collage-frame-sound.md` 的六阶段帧语法。逐帧设计不是手写每一帧，而是定义关键状态和由 `frame` 驱动的 `opacity / translate / scale / rotate / clip / pathProgress / cameraScale`。每个 beat 默认只有一个主镜头运动；纸片和装饰不持续无目的漂浮。

`OutroCTA` 必须声明 `voiceSource`、`spokenActions` 和 `finalHold`。画面按钮、印章和引导词只能来自 `spokenActions`；没有说“关注、转发、扫码”，组件就不能自行补齐平台套路。

## Remotion 思想到 HyperFrames 的翻译

| Remotion 概念 | 本 Skill 中的对应做法 |
|---|---|
| `Composition` | 一条可渲染视频或一个子成片段 |
| `Sequence from/durationInFrames` | `start/end/duration` 时间段表 |
| `props/defaultProps` | 组件参数 JSON |
| `calculateMetadata` | 根据音频/视频/字幕动态算总时长、分辨率和导出名 |
| `useCurrentFrame + interpolate` | 明确起止帧的 GSAP/FFmpeg/overlay 关键帧 |
| caption pages / tokens | 字幕页、逐词时间、当前词高亮 |
| transparent render | 透明叠层单独导出后再合成 |
| still render check | 抽关键帧和局部放大图做 QA |

## 落地顺序

1. 先把口播稿或 ASR 切成时间段。
2. 给每段标注信息功能：hook、反差、示例、清单、解释、金句、收束。
3. 选择组件，而不是直接写视觉效果。
4. 填组件参数和安全区。
5. 再生成 HyperFrames HTML / FFmpeg filter / 透明叠层。
6. 渲染后按组件 QA 清单抽帧检查。

## 禁止

- 不要把所有卡片都写成一次性布局。
- 不要把 `StepList` 的每一项默认包装成独立圆角卡；先用同一平面的编号和文字建立顺序。
- 不要把深绿色、毛玻璃和 dashboard 卡片墙写成组件库默认皮肤；组件继承当前 `style-preferences.md`。
- 不要在组件里硬编码具体人物位置；人脸安全区必须来自当前视频抽帧或用户指定构图。
- 不要让大字、信息卡、双语字幕和贴纸同时抢同一块区域。
- `HumanPiP` 和 `SplitPersonEvidence` 必须复用连续人物主轨，不能用人物截图替代。
- 不要把 Remotion 的商业许可、React 项目结构或依赖默认引入本 Skill，除非用户明确要做 Remotion 项目。
