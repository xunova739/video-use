# 剪辑 Skill 目录

这里存放 `video-use` 的专业剪辑能力；根目录的 [`SKILL.md`](../SKILL.md) 仍是实际媒体执行入口。

| Skill | 角色 | 典型输入 | 交接结果 |
|---|---|---|---|
| `eagle-shot-library` | Eagle 素材真源与镜头资产闭环 | 原视频、参考视频、Eagle 库 | 入库校验、单镜头候选、复刻评分与代码化交接 |
| `interview-verbatim-cut` | 访谈纸剪与溯源 | Markdown、SRT/VTT、ASR JSON | 可审计的原句纸剪 |
| `talking-head-video-polish` | 口播与录屏成片包装 | 锁定旁白、EDL、字幕、视觉 brief | Cue Sheet、包装方案与 QA 记录 |
| `manim-video` | 数学/图解动效 | 分镜、数据、配音节奏 | 可嵌入的动效素材 |
| `cyxj-hyperframes-workbench` | HyperFrames 工作台桥接 | 需要官方组件/案例的工程 | 可验证的 HyperFrames 项目 |
| `cyxj-remotion-starter` | Remotion starter 桥接 | 批量或数据驱动 React 视频工程 | 保持闭包的 starter 项目 |

## 路由顺序

`Eagle 素材 → eagle-shot-library（需要建库/复用时） → interview-verbatim-cut（需要纸剪时） → video-use → talking-head-video-polish → 最终 MP4 QA`

HyperFrames、Remotion、Manim 都是按镜头或项目选择的执行器，不是第二条默认主链。选择它们时，先读对应 `SKILL.md`，并在素材项目目录中运行依赖安装、类型检查、静帧检查和最终帧检查。

## 边界

- 不在这里保存用户的原始素材、`.env`、中间渲染文件或最终视频；它们属于素材项目的 `edit/` 目录。
- Remotion 与 HyperFrames 的完整第三方工作台保持各自仓库，不能只复制其中的 `SKILL.md`。
- `数据资产` 只保留内容资产与别名路由；这里是剪辑能力的唯一实现真源。
