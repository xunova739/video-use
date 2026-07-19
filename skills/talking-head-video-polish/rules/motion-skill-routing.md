# 动效 Skill 路由规则

目标：让 `@video-polish-skill` 在口播/录屏视频里正确引用外部动效 Skill，而不是把所有动效都手写进一个剪辑工程。先判断口播信息功能，再选择最合适的动效供应商。

## 总原则

- `@video-polish-skill` 负责成片判断：哪里需要动效、动效服务什么信息、是否遮挡人物、是否通过抽帧 QA。
- `@hyperframes` 负责 16:9 主合成、底片视频、音频、字幕、HTML 浮层和最终渲染；其当前执行真源是 `aliases.md` 指向的工作台项目级官方 Router。既有 `@hyperframes-legacy` 只保留制作经验，契约冲突时不抢优先级。
- `@hyperframes-gsap` 负责 HyperFrames 内部的动效写法。凡是写 GSAP timeline、浮窗、卡片、气泡、关键词飞入，都先按 GSAP Skill 的规则学习：用 `gsap.timeline()`、`from()`、`to()`、`stagger`、`labels`，优先动画 `x/y/scale/opacity/autoAlpha`，不要动画 `top/left/width/height`。
- `@hyperframes-workbench` 和 `@remotion-starter` 是项目脚手架 / 工作台供应商，不是新的主渲染入口。HyperFrames 工作台只在明确需要 CYXJ 组件/案例时调用；Remotion starter 只在明确点名该 starter，或没有更窄专项 Skill 且需要完整通用工程时调用。
- vibe-motion 系列 Skill 只作为 slot 供应商：生成透明 MOV/WebM、HTML 动画或可嵌入素材，再交给 HyperFrames / FFmpeg 合成。
- 不为了炫技调用动效。每个动效都要能回答：它是在解释流程、显示设备上下文、增强关键词，还是提供段落转场。
- 动效需要 whoosh、impact、click、snap、riser 或 BGM 时，同时加载 `audio-sfx-routing.md`；视觉 slot 只声明落点，声音素材、帧偏移、对白保护和试听由 Motion Cue Sheet 管理。
- 参考图只吸收构图、视角和动效感觉，不能直接抽帧带入无关 UI。抖音点赞数、搜索框、播放器控件、无关昵称、平台浮层等都必须移除或重建。

## 小标签与 Hero Type 的边界

用户说“大字弹出、砸下来、关键词冲撞”时，默认指 `Hero Type / Impact Typography`，不是把底部字幕加粗：

- `Label / Lower Third` 服务身份和解释，通常落在桌面、画面下沿或安全区，尺寸克制，可以带底板。
- `Hero Type / Numeric Punch / Center Slam Word` 服务冲突、数字和情绪重音，必须成为该帧第一视觉锚点；优先占用人物之间、人物上方或画面中央的真实负空间。
- 关键数字或双字词在 1080p 里，主体字高可先按约 280-420px 试排；这只是起点，最终以构图和用户参考为准。若缩在桌面上、只比字幕大一两倍，仍属于标签，不叫“大字冲撞”。
- 立体感可以来自 2-3 层短挤出阴影、明暗渐变、细描边、透视偏移和落地后的衰减震动；材质色先继承当前环境。明亮访谈不默认使用粗黑边和深色挤出，也不能靠绿色发光、毛玻璃卡片或廉价霓虹代替重量。
- 砸字先确定 `landing frame`，再设计下落、超调和 6-12 帧衰减震动；impact 同帧，whoosh 提前 1-2 帧。
- 辅助语降为眉题或小标签，主数字/关键词不能被解释文字分走权重。
- “不遮脸”不是“只能缩小”。先找人物之间的负空间、调整字形比例或竖向组合；实在没有空间，再换成下方横条或短暂分屏。

## 路由表

| 场景 | 首选 Skill | 用法 | 注意 |
|---|---|---|---|
| 手机微信发消息、ClawBot 回复、消息气泡、用户插话纠偏 | `@wechat-2d-render` | 只有需要重建消息顺序、气泡入场或原证据不可读时才生成透明层；已有可读截图/录屏直接做 `EvidenceWithPiP` | 不要整条视频都套聊天窗口，只用于 1-2 个关键段落 |
| 电脑端工作、Codex 在本地跑、项目文件/终端/浏览器/后台系统 | `@three-computer-shell-render` | 把录屏、截图或 canvas 放进 3D 电脑屏幕，表现“家里电脑继续干活” | 手机场景不要误用电脑壳；电脑壳只服务设备上下文 |
| 轻量浮窗、流程链路、关键词卡点、技术词解释、对照卡片 | `@hyperframes` + `@hyperframes-gsap` | 直接在 HyperFrames 16:9 composition 里做 GSAP 动画 | 先建静态 hero frame，再用 GSAP 从隐藏/偏移状态进入 |
| 想从 CYXJ HyperFrames 案例、组件注册表或生产工作台起步 | `@hyperframes-workbench` + `@hyperframes` | 工作台供应候选组件和案例，当前官方 HyperFrames 负责实现与验证 | 默认只借镜头形态；显式选择 `cyxj-near-inheritance` 才映射品牌视觉 DNA，作者身份资产始终不带入 |
| 明确点名 CYXJ Remotion starter，或没有更窄专项 Skill且要搭建完整批量/数据驱动 React 视频工程 | `@remotion-starter` | 保留完整 `kit + template + 项目内 Skills + QA` 闭包启动工程 | `remotion-3d-ticker`、`remotion-vinyl-player` 等点名专项任务优先走专项 Skill；一次性标题和普通口播也不进 starter |
| 提示词原文、用户对 AI 下达的一大段指令、命令输入过程 | `claude-typer` 或 HyperFrames GSAP 打字效果 | 生成打字机式提示词动效，作为短插片或浮层 | 用户明确要“Claude 风格打字”时用 `claude-typer`；普通短句用 GSAP 即可 |
| 进度、完成度、任务推进、从 0 到 100 的流程表达 | `ruler-progress-render` | 生成尺子进度条透明动效或独立插片 | 只用于真实需要“进度/刻度”的段落，不替代字幕 |
| 标题揭示、章节开场、关键词被光扫出来 | `light-spotlight-render` | 生成聚光灯扫字 HTML 动画或透明背景素材 | 适合片头/章节，不适合信息密集解释段 |
| 静态 SVG、架构图标、产品 Logo 要组装成动效 | `svg-assembly-animator` | 把 SVG 生成透明序列帧或 MOV，再合成进主视频 | 先保证 SVG 干净分层；别把复杂 UI 截图当 SVG 组装 |
| 地理路线、跨城市/跨国家工作流、远程协作空间感 | `threejs-earth-render` | 生成 16:9 地球航线/飞线片段 | 只有叙事里真的有地域迁移时才用 |
| 照片墙、素材回顾、发布成果展示 | `remotion-3d-ticker` | 做素材墙/照片瀑布流插片 | 避免喧宾夺主，最多作为转场或结尾展示 |

## 外部工作台边界

- 两套工作台的来源、安装提交和更新命令统一查 `@video-workbench-registry`。
- 两个窄入口 Skill 的可恢复真源就在本仓 `.codex/skills/cyxj-*`，不是外部未跟踪目录；外部完整工作台仍各自在 `/Users/xunova/Developer/` 下独立维护。
- HyperFrames 工作台没有内置起步模板；新工程仍从当前 `npx hyperframes init --example blank` 开始，再把本地风格包写成项目 `visual-style.md` 或 `DESIGN.md`。
- Remotion starter 的内部 `produce / overlay / evolve`、QA 脚本和 `kit/` 有相对路径依赖，必须整仓使用，不能把三个 SKILL.md 散装进全局 Skill 目录。
- 用户视觉偏好继续以本 Skill 的 `style-preferences.md` 为真源；HyperFrames 项目把它投影为 `visual-style.md`，Remotion 项目把可执行值投影到 `kit/theme.ts` 或项目 token 产物。
- 外部视觉 DNA 只有经过用户明确选择并写入 `style-preferences.md` 的具名项目皮肤才能采用。当前默认只确认了编辑大字、角落真人、分屏和逐项出现；CYXJ 的暖米色、陶土橙、字体、纹理和 timing 只在 `cyxj-near-inheritance` 中启用。作者姓名、人像、Logo、邮箱和固定署名始终不进入用户风格。
- 最终验收仍回到 `render-quality-gates.md`：检查真实导出视频，而不是工作台 demo 或工程预览。

## 本条 ClawBot / 微信 / Codex 视频的默认选择

这类“手机微信 -> ClawBot -> 家里电脑 Codex -> 项目上下文 -> 返回微信”的视频，默认动效组合是：

1. 开头 hook：HyperFrames + GSAP，做标题和微信气泡弹出。
2. 手机侧：`@wechat-2d-render`，展示微信消息、ClawBot 回复、用户中途纠偏。
3. 电脑侧：`@three-computer-shell-render`，展示 Codex / 本地项目 / 浏览器后台正在处理。
4. 中间链路：HyperFrames + GSAP，做 `微信 -> ClawBot -> Codex -> 项目文件 -> 微信` 的流程链路。
5. 技术词解释：HyperFrames + GSAP，按口播卡点逐个落下 `协议`、`Session`、`launchd`、`日志`、`权限`。

## 微信和电脑壳 slot 验收

微信聊天 UI：

- 必须按消息顺序演示：先出现用户发出的绿气泡，再出现 ClawBot / Codex 的处理中回复，再展示用户插话纠偏或追问；不要一开始把所有消息同时摆满。
- 用户头像使用用户指定头像；机器人头像使用 ClawBot/龙虾等明确标识，不能退化成随机字母头像。
- 如果用户说“人不用出现”，手机壳里只展示聊天内容和必要 UI，不要保留真人画面或社交平台外壳。
- 消息内容要来自当前脚本和真实工作流，例如“字段能不能改”“紧急任务能不能调人”，不要用泛泛的占位示例。

电脑壳 / Codex 屏幕：

- 屏幕内容优先使用 HTML/录屏直接映射进 3D 屏幕，不要把模糊抽帧当成最终画面。
- 录屏如果打字慢，可以在 slot 内做加速或剪点；不要让观众等慢速输入。
- 视角要先服务可读性，再服务 3D 感。用户要求右下/右侧斜视时，键盘可以突出，但屏幕文字仍必须能看清。
- 电脑壳必须先导出独立视频并抽帧检查，再进入全片合成。检查点包括屏幕清晰度、键盘露出比例、外壳是否被裁、是否撑满 16:9。
- 解释性说明文字不要直接写在画面上，例如“屏幕里播放的是你的录屏”。能用画面表达的，用动画表达；只有用户明确要求科普标注时才加短标签。

## GSAP 学习与实现要求

写 HyperFrames 动效前，必须按 `@hyperframes-gsap` 的规则约束：

- 用 timeline 管理段落，不用散落的 `delay`。
- 入口动效优先 `gsap.from()`，以静态 CSS 的最终位置为准。
- 卡片/关键词逐项出现用 `stagger`，不要手写一堆重复 tween。
- 只动画 transform 和透明度相关属性：`x`、`y`、`scale`、`rotation`、`opacity`、`autoAlpha`。
- 避免 `repeat: -1`；需要循环时按片段时长计算有限 repeat。
- HyperFrames timeline 必须同步构建并注册，不能放进异步回调里。
- 每个 slot 写清楚 `start`、`duration`、信息功能、避让区域和 QA 抽帧点。

## 合成顺序

1. 先用 ASR / 剪辑表确认时间段。
2. 再给每段标注信息功能：hook、流程、对照、概念、示例、结论。
3. 选动效供应商：微信 UI / 电脑壳 / GSAP 卡片 / 其他 vibe-motion slot。
4. 外部动效导出透明素材或可嵌入 HTML。
5. HyperFrames 做主 16:9 合成。
6. 最终视频抽帧 QA：脸、嘴、字幕、气泡、卡片、透明边缘、字体基线、技术词拼写。
7. 有声音设计时做视听联合 QA：逐词落点、素材可听性、对白清晰度、耳机/电脑/手机外放。

## 不要这样做

- 不要因为安装了 vibe-motion Skill，就每段都塞一个动效。
- 不要把手机微信消息放进电脑壳里，也不要用微信 UI 表达电脑端实际处理。
- 不要让 GSAP 卡片、底部字幕、微信气泡同时重复同一句话。
- 不要把贴在桌面上的小号粗体数字称为 `NumericPunch`；如果它没有成为第一视觉锚点，就按标签重新设计。
- 不要把外部 Skill 的 demo 原样塞进成片；必须改成当前口播语义和视觉风格。
- 不要绕过 `render-quality-gates.md`。任何透明层、电脑壳、聊天 UI 和 GSAP 大字都要抽帧看实际渲染结果。
