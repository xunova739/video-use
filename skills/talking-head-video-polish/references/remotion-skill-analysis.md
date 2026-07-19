# Remotion 官方 Skill 分析与吸收记录

分析日期：2026-05-27
来源：`https://github.com/remotion-dev/skills`，本次临时克隆到 `/private/tmp/remotion-skills`。

## 仓库结构

Remotion skills 仓库当前核心结构：

```text
skills/remotion/SKILL.md
skills/remotion/rules/*.md
skills/remotion/rules/assets/*.tsx
src/Root.tsx
src/index.ts
package.json
```

主 skill 是 `remotion-best-practices`，定位是“Video creation in React”。它不是一个现成视频模板库，而是一套教 coding agent 正确写 Remotion 视频项目的规则集合。

## 关键能力

| 能力 | Remotion 做法 | 本 Skill 吸收方式 |
|---|---|---|
| 组件复用 | React component + props | `rules/remotion-component-protocol.md` 定义组件协议 |
| 时间线 | `Sequence` / `Series` / `durationInFrames` | `start/end/duration` 时间段表 + Master Timeline |
| 动态时长 | `calculateMetadata` | 先从音频/字幕/视频算时长，再定视觉时长 |
| 帧级动画 | `useCurrentFrame` + `interpolate` | 明确起止帧，GSAP/FFmpeg/overlay 共享进度变量 |
| 字幕页 | Caption JSON + TikTok pages + token highlight | 字幕页、逐词高亮、中文主字幕/英文辅助字幕 |
| 字体和文本测量 | font loading + measureText / fitText | 文本 fit check、基线检查、最长句抽帧 |
| 透明导出 | ProRes 4444 / VP9 WebM | 透明叠层硬约束 |
| 单帧检查 | `remotion still` | 最终视频抽帧 + HyperFrames lint/inspect |
| 示例代码 | typewriter、word highlight、bar chart | 沉淀为组件类型，不直接复制代码 |

## 已吸收的规则文件

- `rules/remotion-component-protocol.md`：组件协议、props、safeArea、qa。
- `rules/long-video-assembly.md`：长篇动效装配、章节、gap 节奏、动态时长。
- `rules/style-preferences.md`：风格包、参考图吸收、业务/教学/竖屏模板。
- `rules/transparent-overlay-constraints.md`：透明 WebM / ProRes / PNG 序列、alpha QA、合成顺序。
- `rules/face-safe-zones.md`：人脸/嘴/手势/平台 UI 避让，含 `keynote-overlay-right-face`。
- `rules/bilingual-layout.md`：中英双语字幕层级、断句、基线、信息卡关系。
- `rules/render-quality-gates.md`：渲染前检查、单帧检查、文本测量、导出参数和失败即修。
- `rules/cover-handoff.md`：连接视频成片 Skill 与 `@cover-skill`，把视频主题、钩子、风格和平台需求交给封面 Skill，而不把封面人像规则塞进成片规则。

## 没有直接吸收的部分

- 默认主链不引入 Remotion 项目脚手架。当前用户主链路仍是 HyperFrames / FFmpeg / 本地视频，不是 React 视频应用。
- 不默认安装 Remotion scoped packages。新增依赖会增加维护成本，并且 Remotion 有公司使用 license 边界。
- 不复制 TSX 示例代码。示例只作为组件抽象参考：打字机、词语高亮、柱状图。
- 不把 voiceover 固定为 ElevenLabs。现有本地工作流已经有 Whisper / 豆包 / ElevenLabs 的分层策略。
- 不把 MapLibre、3D、Lottie 作为默认规则。它们是高级可选组件，只有用户明确需要地图、3D、Lottie 时再扩展。

## 与用户参考图的对应沉淀

参考图呈现的是一个竖屏知识视频模板：

- 顶部平台状态栏和黑边不可用。
- 右侧真人半脸是可信度锚点，需要保护眼睛、嘴和脸轮廓。
- 中央偏左是白底表格浮层，适合做“证据/Skill 表格/清单”组件。
- 底部是中文大字幕 + 英文辅助字幕，必须保留手势条安全距离。
- 左上角可以有轻装饰或贴纸，但不能干扰主标题和状态栏。

因此当时新增了 `keynote-overlay-right-face` 方向，作为该参考图对应的具名案例。2026-07-11 起它不再是用户默认模板；当前默认视觉以 `../rules/style-preferences.md` 的 `editorial-chapter-pip` 为准。

## 后续扩展建议

1. 增加真实组件模板目录，例如 `components/hook-title.md`、`components/wrong-vs-right.md`、`components/bilingual-caption.md`。
2. 给每个组件加一张 `props schema` 和 QA checklist。
3. 做一个 `storyboard-to-components` 脚本，把剪辑表转成组件 JSON。
4. 后续如果确实要做批量视频 SaaS，再新增 Remotion 专用 Skill，而不是改掉当前口播视频 Skill。
5. 发布资产包可以继续扩展为脚本：从视频剪辑表自动生成封面 brief，再调用 `@cover-skill` 产出横竖屏封面。

## 2026-07-11 边界更新：独立安装 CYXJ Remotion 工作台

用户明确要求安装 `chenyuxiaojin/cyxj-remotion-starter` 后，Remotion 从“只吸收组件思想”扩展为“可显式选择的独立工作台”，但没有改写默认主链：

- 完整仓库安装在独立项目目录，保留 `kit/`、`template/`、三个项目内 Skill、Hooks 和静帧 QA 的依赖闭包。
- 当前项目只暴露窄入口 `@remotion-starter`；普通口播、HyperFrames slot 和一次性轻动效不触发。
- 用户风格继续读取 `rules/style-preferences.md`；组件输入继续服从 `rules/remotion-component-protocol.md`；最终验收继续服从 `rules/render-quality-gates.md`。
- `.claude/settings.json` 与 Hooks 只在 Claude Code 协议下生效。Codex 使用时手动执行官方核查、typecheck、静帧 QA、语义审查和最终 MP4 抽帧。
- `cyxj-remotion-evolve` 不成为第二份沉淀真源；长期规则仍先过本地 `SEDIMENT_GATE.md`。
