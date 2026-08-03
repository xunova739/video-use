# 锁定旁白动效片生产协议

本协议用于旁白已经定稿、画面需要从零设计的完整动效片。它吸收“独立动效导演”式提示词中可复用的生产纪律，但不绑定某个 TTS、ASR、图片模型或渲染供应商。

## 一、三个真相源

- **文本真相源**：客户确认的锁定旁白，决定“说什么”。除非客户解锁，不得增删、改写或调序。
- **时间真相源**：最终配音母带，决定“什么时候说到”。ASR 只能对齐它，不能反过来修正文案。
- **视觉事实源**：锁定旁白和客户素材。事实敏感项目中，屏幕可读文字、数字、图表结论不得引入旁白之外的新事实。

必须先锁定最终音频母带，再建立画面时间轴。先用临时声音做动画、最后替换配音会让全片漂移。

### 母带指纹与级联失效

锁定不只写文件名，还要记录最终声音母带的 `SHA-256`、时长、采样率和声道。任何人工去气口、删停顿、补录、拼接 CTA、调整源区间或重新导出，只要母带 hash 改变，就视为新时间线：

- 旧 `SRT`、逐词 JSON、Beat Sheet、Motion Cue Sheet、字幕页和动画 cue 全部失效。
- 必须从新母带重新逐词对齐并重建所有下游时间产物，禁止只手改一条字幕或增量平移旧 cue。
- 项目日志要同时记录“旧 hash -> 新 hash、变更原因、重建时间、被废弃产物”。只有 hash 一致的产物才能进入同一轮渲染。

## 二、标准产物链

```text
locked-narration.md
  -> narration-master.wav
  -> alignment.srt + alignment.words.json
  -> beat-sheet.json / beat-sheet.md
  -> asset-manifest.json
  -> assets/background | midground | foreground
  -> Remotion/HyperFrames scene components
  -> mix-master.wav
  -> final.mp4
  -> production-log.md + component-postmortem.md
```

### SRT、逐词 JSON 和 LRC

- `SRT`：句段级起止时间，适合字幕和场景粗分段。
- `alignment.words.json`：每个词的 `start/end/confidence`，用于关键词首次可见帧、撞字和 SFX 卡点。
- `LRC`：歌词同步格式；本流程不依赖它。用户记成 “SAR / STR / LAR” 时，通常实际指的是 `SRT`。

只有 SRT 会把关键词落点粗化到整句边界，因此完整动效片至少保留 `SRT + word timestamps JSON` 两层时间证据。

## 三、Beat Sheet 是创意桥梁

写 Remotion/HyperFrames 代码前，逐场写清：

| 字段 | 含义 |
|---|---|
| `sceneId` | 稳定场景编号 |
| `start/end` | 来自最终音频的场景区间 |
| `narration` | 锁定旁白原文 |
| `informationFunction` | hook / 对比 / 解释 / 证据 / 结论 / 转场 |
| `mainVisual` | 当前唯一主视觉信息 |
| `action` | 主体进入、揭示、强调或离场动作 |
| `cameraMove` | 当前镜头唯一主镜头运动；没有则写 `none` |
| `landingKeyword` | 视觉落地所对应的原词 |
| `keywordTime` | 来自逐词 JSON 的起音时间 |
| `component` | 计划调用或新建的组件 |
| `sfxCue` | 声音类型、提前帧数、落点和增益 |
| `qa` | 必抽帧、可听性、事实与锁稿检查 |

另加两个追溯字段：`intentId/sourceLine` 指向原稿或用户画面要求，`revealPolicy` 说明当前文字是 `setup / landing-word / hold` 中哪一种。这样可以从最终镜头反查它服务了哪条原始意图，也能阻止列表答案提前泄露。

每场只承载一个主信息点。Beat Sheet 未完成前，不进入正式镜头编码。

## 四、生成可分层资产，不是一句一张成片图

- **背景**：旧纸、地图、档案纹理、环境底图。
- **中景**：人物剪影、建筑、设备、场景主体；需要时输出透明底或便于抠像的纯底。
- **前景**：纸片、邮票、图钉、胶带、箭头、档案标签和遮挡转场。
- **代码层**：所有需要准确可读的标题、数字、图表、UI、路径线和字幕，优先用 React/CSS/SVG 绘制。

不要让图片模型生成可读文字、Logo、精确 UI 或事实数字，也不要为每句话生成一张已排版完成的平面图再做平移缩放。分层资产进入场景组件后，才能做景深、遮挡、错位套印和镜头运动。

`asset-manifest.json` 至少记录：

```json
{
  "assetId": "scene-03-halftone-worker",
  "layer": "midground",
  "source": "generated|provided|licensed|code",
  "promptOrOrigin": "...",
  "path": "...",
  "retryCount": 0,
  "fallback": "svg-silhouette",
  "license": "project-only|commercial|n/a",
  "qa": ["no-readable-text", "transparent-edge-clean"]
}
```

同一素材连续失败达到项目设定上限时，降级为 SVG、CSS、几何图形、已有资产复用或改镜头；不要无限重试。

## 五、从资产到成片

1. 用 Beat Sheet 建场景 `Sequence`，时长来自最终音频。
2. 把背景、中景、前景装入分层舞台；可读信息由代码层绘制。
3. 主视觉在 `keywordTime` 对应帧完成首次落地，SFX 绑定同一可见动作。
4. 每镜最多一个主镜头运动；元素进入后稳定停留供阅读。
5. 先渲关键帧和局部音画探针，再渲全片。
6. 对最终文件做逐字锁稿审计、事实审计、完整解码和视听联合 QA。

### 删除旁白与结尾 CTA

- 删除一段旁白后，必须检查新时间线是否产生非预期静音。无对白蒙太奇可以存在，但要写明批准时长、持续视觉动作和 BGM 连续性；不能把“没有人声”误当成“应该安静”。
- 任何跨源原声拼接都要逐词核对源区间、保留 30-200ms 安全余量、做短淡入淡出，并单独测局部响度与真峰值；拼接完成后仍要重跑最终逐词对齐。
- CTA 只能来自锁定旁白或用户批准的同一说话人原声 take。禁止用 TTS、相似音色或画面口号替代缺失 CTA，也不能凭空增加未说出口的“关注、转发、扫码”等动作。
- 最后一个字结束后要给最终画面和 BGM 留明确 hold；hold 时长来自 Beat Sheet，不靠播放器尾帧偶然停住。

### 原稿到画面的覆盖审计

渲染前建立轻量映射表：`intentId -> 原稿命题/画面要求 -> 最终场景 -> 证据 -> QA 时间窗 -> covered/changed/dropped`。若原始方案要求真实录屏占主体，而最终改成抽象动画或纸张拼贴，必须把它记为有理由的设计变更，不能默认视为“风格等价”。

完整通用 Remotion 工程路由到 `@remotion-starter`；现有口播主合成可继续由 `@hyperframes` 或 `video-use` 执行。本协议只规定导演、时间与验收边界。

## 六、用 Decision Receipt 代替隐藏思维链

提示词里所谓“输出 AI 的思考”，应落成可审计的制作决策：

| 字段 | 记录内容 |
|---|---|
| `evidence` | 音频词点、用户反馈、抽帧、波形、技术限制 |
| `decision` | 这次选择了什么 |
| `alternatives` | 简短列出未采用方案及原因 |
| `action` | 实际改了哪个场景、组件或资产 |
| `verification` | 用什么输出证明它成立 |
| `reusableCandidate` | 是否形成组件、风格 token 或检查规则 |
| `promotionTarget` | 项目日志 / 组件协议 / 风格规则 / QA 规则 |

这样既能复盘专业判断，也不会把不可验证的长篇推理伪装成生产证据。

## 七、沉淀闸门

- 单片时间点、API 调用、文件路径、重试和素材授权：留在项目 `production-log.md`。
- 同类镜头重复两次以上且接口稳定：进入组件协议。
- 经用户确认、可跨项目复用的颜色、材质和运动语法：进入风格规则。
- 多次返工出现的客观错误：进入 QA 或复盘 SOP。
- 模型 ID、音色 ID、密钥和供应商临时限制：留在项目工具配置，不写进长期风格身份。

模板见 `assets/templates/motion-production-log.md`。
