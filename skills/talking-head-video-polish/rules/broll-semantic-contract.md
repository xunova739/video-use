# B-roll 信息语义合同

目标：让每条 B-roll 先成为可复述、可删减、可验收的信息单元，再进入素材匹配、组件选择和动效设计。B-roll 不是“让画面丰富”的填空层；它只在提供证据、解释关系、展示动作/结果或承担明确节奏/情绪任务时存在。

## 两个入口问题

逐镜先问：

1. 陌生观众不读制作说明，只看 hero frame 或 1-2 秒短时首读，最可能理解成什么？
2. 下一步制作 Agent 只读分镜，能否准确复述这镜必须表达什么、什么不能丢？

1-2 秒是短视频的常用首读检查窗口，不是所有镜头的固定时长。复杂证据可以继续停留，但第一眼至少要认出主体、任务与当前主角。

## 先锁语义，再选形式

每镜先写：

```text
spoken_claim: 此时口播的核心命题
must_convey: 画面必须多传达的一句可验证信息
broll_function: evidence / explain-relation / action-result / rhythm-emotion / none
evidence_class: self-recorded / official / reconstruction / metaphor / none
hero_subject: 唯一主视觉主体
required_change: 必须出现的动作或状态变化
required_relation_or_cause: 必须看懂的关系或因果
deletion_cost: 删除后损失的事实 / 关系 / 证据 / 节奏 / 情绪
decision: KEEP / SIMPLIFY / REPLACE / DELETE
asset_source: self-recorded / official / licensed / generated / reconstruction / none
asset_status: READY / NEED_RECORD / NEED_FIND / CAN_GENERATE / BLOCKED / DELETE
rights_status: owned / authorized / reference-only / pending / n-a
fallback: return-to-a-roll / narrow-claim / delete-block / replace-form
delete_if_missing: yes / no
optional_forms: 可以替换的表现形式
forbidden_misread: 禁止让观众误解成什么
viewer_answer: “陌生观众看完能否回答______？”
```

`must_convey`、`forbidden_misread`、`viewer_answer` 是下游不变量。录屏、实拍、关系图、信息卡、图表、隐喻、Remotion 组件都只是 `optional_forms`，不能因为换组件而丢失信息目标。

逐镜交付时至少把 `must_convey / deletion_cost / decision / forbidden_misread / viewer_answer` 明示给下游，不只在内部思考。否则下一步 Agent 仍可能保留漂亮形式、丢失信息任务。

## 开拍前素材就绪

A-roll 尚未正式录制时，同时读取 `preproduction-visual-readiness.md`，使用 `../assets/templates/preproduction-visual-readiness.md`。语义合同回答“镜头为什么存在”，视觉就绪单回答“开拍前能否取得正确素材”；两者不能合并成一个模糊的素材备注。

- `READY`：来源、文件、权利和语义匹配已确认。
- `NEED_RECORD`：必须补录自有操作、实验、实拍或 CTA。
- `NEED_FIND`：必须寻找可追溯官方或授权素材。
- `CAN_GENERATE`：允许 AI/代码生成解释或氛围资产，不代表已经生成并通过 QA。
- `BLOCKED`：证据或权利条件无法满足，必须缩窄口播、删除完整语义块或延后。
- `DELETE`：删除后无必要损失，不再采购素材。

`evidence_class` 为 `self-recorded / official` 时，`asset_source` 不得是 `generated / reconstruction`；出现冲突直接标 `BLOCKED`。真实人物画像和新闻/事件画面同样不能由 AI 生成结果冒充事实素材。

面向公开发布时，`rights_status=reference-only / pending` 的外部素材不得标成 `READY`；只学习其构图、运动或信息组织，不能把原画面带进正式剪辑。

素材取得优先级是 `自有真源 → 官方来源 → 已授权外部素材 → AI 生成解释/氛围 → 代码抽象 → 回 A-roll/改稿/删除`。搜索词从 `主体 → 动作 → 结果` 出发，不以“科技感”“高级空镜”等宽泛风格词作为信息任务。

## 证据阻断门槛

口播出现第一人称运行、官方主张、实验、跑分、安全或权限结论时：

- 先列出必须到位的自有录屏、原始实验、日志、截图或官方页面。
- 真源缺失时标记 `REPLACE / evidence-blocked`，不以重建 UI、仪表盘、图标或冲击动画进入正式剪辑。
- 重建画面必须标 `reconstruction`，只解释机制，不能让观众误认成真实产品界面、官方原文或测试结果。
- 跑分、增长率、排名等大数字必须与样本身份、适用范围、个人/内部测试、非公开基准等边界同屏可读；不能用视觉权重悬殊的免责声明补救第一印象。
- 证据身份和实验条件先建立，结果动画后进入；最终 hero frame 继续保留边界，不能在大数字出现后只剩一个小标签。
- 没有真实中间轨迹时，不得为计数器、仪表盘或“冲分”动画虚构 `62 → 74 → 86` 之类过渡分数。可直接从遮挡、模糊或空位揭示真实结果。
- 若数字只能制造情绪、不能证明结论，降级、重做或删除。

## B-roll 功能

| 功能 | 必须提供什么 | 常见合格形式 | 不能用什么替代 |
|---|---|---|---|
| `evidence` | 口播之外可核验的事实、来源或结果 | 自有录屏、官方页面、原始截图、数据真源 | 泛科技空镜、模拟 UI、无来源数字 |
| `explain-relation` | 主体之间的结构、归属、对比或因果 | 关系图、同主体双路径、逐步装配 | 只罗列名词、无方向箭头、神秘能量线 |
| `action-result` | 谁做了什么，以及 before / trigger / after | 连续录屏、动作链、状态对照 | 只有最终完成页、只有命令没有结果 |
| `rhythm-emotion` | 明确的换气、情绪或期待任务 | 人物回主、环境空镜、短留白、节奏切 | 仅为了“画面一直在变”的随机素材 |
| `none` | 没有新增信息或明确节奏任务 | 回到 A-roll 或删除 | 用“高级”“丰富”“科技感”当理由 |

文字只重复口播时，判断它是否是公式、标题、数字边界或记忆锚点；若不是，字幕已经承担原话，不再做第二份大字复读。

## 删除测试

- `KEEP`：删除会损失必要事实、证据、关系、因果或状态变化。
- `SIMPLIFY`：有轻微理解、节奏或情绪价值，但可回到 A-roll、缩短或减少元素。
- `REPLACE`：信息值得保留，当前形式却看不懂、证据身份不清、认知负担过高或容易误导。
- `DELETE`：删除后事实、关系、证据、节奏和情绪均无实质损失。

“信息有价值”不能自动得到 `KEEP`。如果观众看不懂当前画面，应 `REPLACE`，而不是保留一个只有导演自己理解的方案。

## 观众可读性

检查短时首读：

- 第一眼主角是谁？人物、证据、数字、机制、动作还是情绪空间只能有一个优先级最高。
- 观众最可能复述什么？与 `must_convey` 是否一致？
- 是否依赖小字、行业背景或导演脑补才能成立？
- 大数字、成绩与风险边界是否同等可读，还是免责声明永远缩成无效小字？
- 字幕、标题、卡片、证据和人物是否同时争主角？若是，拆镜、逐项出现或降权。

## 证据与机制完整性

证据镜头必须区分：

- `self-recorded`：用户自己的录屏、实拍、运行结果。
- `official`：官方页面、文档、发布说明；保留足够来源上下文。
- `reconstruction`：用于解释关系的代码化复刻或重建 UI；明确它不是原始证据。
- `metaphor`：只在抽象机制确实需要时使用；必须能映射回真实主体与关系。

涉及动作、实验、安全边界或状态变化时，按需检查：

```text
主体：谁或什么是主角
动作：它做了什么
作用对象：动作落在谁/什么上
关系或因果：为什么前一状态导致后一状态
状态：before / trigger / after
```

不是所有静态章节页都要机械填满五项；只有缺失某项会造成误读时才把它列为必需。

## 转场语义

关键转场写：

```text
from_state:
shared_object:
to_state:
sound_cause:
```

Match cut、J-cut、L-cut、推拉或叠化只是手段。形状相似不等于语义有因果；若没有共享对象、动作、状态或声音触发，使用硬切或 0.2-0.5 秒 breathing gap 更诚实。

不得为了让转场“顺”而发明事实关系，例如把“跑分后接安全风险”自动解释成“高分暴露了风险”。先检查脚本或证据是否真的建立因果；没有就把它当章节并列或话题转折，使用清楚的硬切、章节词或人物回主。

从证据切回建议、态度、风险判断或 CTA 时，主角已经变回讲述者，优先让人物回主。机制连续解释过密时，用人物、章节大字或短留白重置注意力，而不是再加一个转场特效。

## 分镜交接表

至少输出：

| 镜头 | spoken_claim | must_convey | broll_function | hero_subject | required_change / relation | deletion_cost | decision | asset source/status | fallback | forbidden_misread | viewer_answer |
|---|---|---|---|---|---|---|---|---|---|---|---|

若进入正式制作，再补证据路径、时间码、画幅、安全区、人物布局、字幕策略、组件和声音 cue。没有最终音频时只锁顺序、语义和开拍前素材状态，不伪造逐秒时间；SRT 句段也不能冒充逐词落点。视觉就绪通过的条目再进入正式 Beat Sheet 与 `asset-manifest.json`。

## 不沉淀为硬规则

- 不把某门课程的“单屏最多两三类元素”“主体占画面三分之二”等经验升级为所有画幅的绝对数值。
- 不把波点、纸张、摩尔纹、某老师或某博主风格写成默认视觉身份。
- 不把项目镜头编号、素材 item ID、临时时间码或具体案例写进长期 Skill。
- 不让 B-roll 合同替代内容判断、事实核验、安全区、ASR 对齐和最终成片 QA；它只负责锁定镜头为什么存在。
