---
name: cyxj-remotion-starter
description: 以完整项目脚手架方式调用 chenyuxiaojin/cyxj-remotion-starter，包括 kit、template、项目内 produce/overlay/evolve Skills 与静帧 QA。仅在用户明确点名 CYXJ Remotion starter/工作台，或要从完整通用脚手架建立批量、数据驱动的 React 视频工程时使用。仅提到 Remotion，或点名 remotion-3d-ticker、remotion-vinyl-player 等专项 Skill 时不触发。
---

# CYXJ Remotion Starter

把仓库作为强目录依赖的 Remotion 工作台使用。不要把三个内部 Skill 拆到全局目录。

## 固定位置

- 工作台：`/Users/xunova/Developer/cyxj-remotion-starter`
- 用户风格：`/Users/xunova/Developer/video-use/skills/talking-head-video-polish/rules/style-preferences.md`
- 组件协议：`/Users/xunova/Developer/video-use/skills/talking-head-video-polish/rules/remotion-component-protocol.md`
- 成片门禁：`/Users/xunova/Developer/video-use/skills/talking-head-video-polish/rules/render-quality-gates.md`
- 纯旁白 VOX 门禁：`/Users/xunova/Developer/video-use/skills/talking-head-video-polish/rules/pure-narration-vox-director-gates.md`
- 沉淀闸门：`/Users/xunova/数据资产/ai 业务运营/编程Agent中心/harness-rules/SEDIMENT_GATE.md`

## 结构边界

- `kit/` 是共享组件、镜头与 token 层。
- `template/` 是实际可运行的出片工程；npm 命令只在这里或它的完整副本中运行。
- `.claude/skills/` 的 `cyxj-remotion-produce`、`cyxj-remotion-overlay`、`cyxj-remotion-evolve` 依赖同仓路径，只在工作台项目内使用。
- `.claude/settings.json`、Hooks 和 Agent 是 Claude Code 协议。在 Codex 中视为规则参考，不能假装它们已经自动执行。
- 如果已有更窄的专项 Remotion Skill 能直接完成任务，优先用专项 Skill；本入口只负责完整通用脚手架。

## 工作流

1. 先确认用户确实选择该完整工作台。若只是普通口播动效或一个专项镜头，回到 `talking-head-video-polish`、`hyperframes` 或对应专项 Skill。
2. 读取工作台根 `AGENTS.md`、`CLAUDE.md`、`docs/HARD_RULES.md`，再按任务读取内部 produce/overlay Skill。
3. 首次验证或单片制作直接从 `template/` 开始。需要复制新工程时必须保留它与 `kit/`、内部 Skill、QA 脚本的相对路径闭包；不能只复制某个 `SKILL.md`。
4. 先把本地风格包转换成项目设计说明，再把可执行颜色、字体、间距和动效 token 落到 `kit/theme.ts` 或项目级 token 产物。默认 `editorial-chapter-pip` 只映射镜头结构；只有用户明确选择 `cyxj-near-inheritance`，才映射 CYXJ 配色、字体、纹理和动效 timing。作者姓名、人像、Logo、邮箱和固定署名始终不是用户身份资产。
5. 用本地组件协议定义 `component`、`props`、`duration`、`safeArea` 和 `qa`，再实现 React/Remotion 代码。纯旁白长片还要逐 beat 核对 `sceneFamily / enterObject / heroAction / exitObject / screenText / screenTextLanguage / captionPolicy / reuseMode`，不能让导演表中的书页、路径或门禁回退成通用卡片。
6. 全片渲染前先做代表性连续样片：至少覆盖证据入场、关键词抽离、物件变形转场和尾画物件回收。中文项目同时审计所有代码绘制的卡片标题、流程节点和状态词；未获豁免的英文解释词必须在此阶段修正。
7. Codex 模式手动补齐 Claude Hooks 的职责：核对官方文档、运行静态守卫、`npm run typecheck`、`npm run qa:still -- <type>`、语义审查、最终渲染。本机需要复用已安装 Chrome 时，追加 `--browser-executable='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'`；整段渲染先用 `--concurrency=1`，避免多页并发偶发连不上本地 bundle。
8. 对最终 MP4 运行 `ffprobe` 并抽入场、中段、落点和高风险帧。长片 contact sheet 必须来自最终编码文件，实际清点抽帧文件数，并显式追加最终稳定尾画；不能用精选 hero frame 代替全片重复性检查。需要沉淀经验时先过本地 `SEDIMENT_GATE.md`，不要形成第二份长期偏好真源。

## 禁止

- 不在工作台根目录运行 npm 或 Remotion CLI。
- 不把项目内三个 Skill 散装到全局 `skills/`。
- 不把 Claude Code Hook matcher 和 stdin/stdout 协议原样迁到 Codex。
- 不因安装了脚手架就把普通视频主链默认改成 Remotion。
- 不使用未锁版本的 MCP 或依赖进入稳定生产链。

## 完成检查

- [ ] 使用的是完整工作台依赖闭包。
- [ ] 用户风格已映射；CYXJ 视觉值只在显式选择对应项目皮肤时进入，且未混入作者身份资产。
- [ ] Codex 下缺失的 Hook 职责已手动执行。
- [ ] typecheck、静帧 QA、语义审查、渲染和最终帧检查有证据。
- [ ] 纯旁白项目没有生成无来源人物；中文项目的解释性屏幕文字已通过语言审计。
- [ ] 代表性连续样片已证明物件交接成立，最终 contact sheet 覆盖全片并包含尾画。
