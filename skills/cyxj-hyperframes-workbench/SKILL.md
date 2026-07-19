---
name: cyxj-hyperframes-workbench
description: 安全调用 chenyuxiaojin/cyxj-hyperframes 完整生产工作台、组件注册表、案例与制作规范。仅在用户明确提到 CYXJ HyperFrames、陈与小金的 HyperFrames 仓库、想从该仓启动完整工程或复用其组件/案例时使用；普通 HyperFrames 制作不触发。本 Skill 不替代官方执行能力；视觉 DNA 只有在用户明确选择对应项目皮肤时才采用。
---

# CYXJ HyperFrames Workbench

把外部仓库当作项目型工作台使用；实际 HTML、时间线和渲染服从工作台内当前官方 HyperFrames Skills。

## 固定位置与优先级

- 工作台：`/Users/xunova/Developer/cyxj-hyperframes`
- 当前官方入口：`/Users/xunova/Developer/cyxj-hyperframes/.agents/skills/hyperframes/SKILL.md`
- 当前动画入口：`/Users/xunova/Developer/cyxj-hyperframes/.agents/skills/hyperframes-animation/SKILL.md`
- 可选历史单体 Skill：`@hyperframes-legacy`（如已安装，只作制作经验参考，不是当前执行真源）
- 当前用户风格：`/Users/xunova/Developer/video-use/skills/talking-head-video-polish/rules/style-preferences.md`
- 组件协议：`/Users/xunova/Developer/video-use/skills/talking-head-video-polish/rules/remotion-component-protocol.md`
- 动效路由：`/Users/xunova/Developer/video-use/skills/talking-head-video-polish/rules/motion-skill-routing.md`
- 成片门禁：`/Users/xunova/Developer/video-use/skills/talking-head-video-polish/rules/render-quality-gates.md`

工作台任务中，`.agents/skills/hyperframes` 及其路由到的 20 个项目级 Skills 是当前 API、CLI 与确定性契约真源。既有本地 `hyperframes` 不删除、不覆盖，只作为历史制作经验和用户化参考；凡与当前官方契约冲突，以工作台内当前官方 Skills 为准。

## 边界

| 层 | 真源 | 职责 |
|---|---|---|
| 当前执行能力 | 工作台 `.agents/skills/hyperframes` 及其路由 | HTML、CLI、动画和渲染契约 |
| 可选历史能力 | 已安装的 `@hyperframes-legacy`（如有） | 可复用经验；使用前做当前契约兼容检查 |
| 用户偏好 | `talking-head-video-polish/rules/` | 风格包、人物避让、组件语义和 QA |
| 工作台供应 | 本仓 `组件库/`、`参考/`、`视频项目/` | 候选组件、案例和资产 |
| 项目契约 | 新工程的 `visual-style.md` 或 `DESIGN.md` | 本条视频的颜色、字体、构图和禁区 |

默认的 `editorial-chapter-pip` 只借巨型章节字、角落真人、分屏和 stagger 这类镜头形态，不自动读取作者品牌档案。只有用户明确要求“复刻、接近或照着 CYXJ/XCYJ 品牌视觉 DNA 做”并选择本地 `cyxj-near-inheritance` 皮肤时，才读取 `制作规范/notes/MY_VISUAL_DNA.md`；最终真源仍是本地 `style-preferences.md`，且不继承作者姓名、人像、Logo、邮箱和固定署名文案。

## 工作流

1. 读取固定位置中的当前官方 `hyperframes` 入口，再按它的路由读取领域 Skill；不要靠同名自动发现猜优先级。
2. 新工程用当前 CLI 的空白骨架：`npx hyperframes init <dir> --example blank`。仓库本身没有可复制的起步模板。
3. 从本地 `style-preferences.md` 选风格包，按组件协议写成该工程的 `visual-style.md` 或 `DESIGN.md`。默认 `editorial-chapter-pip` 只锁镜头形态；显式选择 `cyxj-near-inheritance` 后才映射上游配色、字体、纹理和 timing。
4. 需要复用时，依次查当前工程、`组件库/COMPONENTS.json`、已发布案例和官方 registry。上游组件只作为候选；先核对确定性、当前 API 和许可证，再复制到工程资产目录。
5. 实现后运行当前 CLI 的统一检查 `npx hyperframes check`；旧工程若仍调用已弃用的 `validate` / `inspect`，先读当前 `hyperframes-cli` 再迁移，不凭旧版本记忆猜命令。
6. 渲染最终视频，并按本地成片门禁抽最终 MP4 的关键帧，不以 HTML 预览代替验收。

## 禁止

- 不把可选历史 `@hyperframes-legacy` 当作当前官方执行契约。
- 不按仓库历史案例或旧 lock 回退当前官方能力层。
- 不原样搬用含无限循环、wall-clock 驱动或旧 API 的历史组件。
- 不把 `.claude/settings.json` 或 `.codex/hooks.json` 当作 Codex App 可直接执行的 Hook 配置；对应守卫必须显式运行。
- 不把视频领域细则复制到根 `AGENTS.md` 或通用 Harness 长文。
- 不把上游作者姓名、人像、Logo、邮箱和固定署名文案混入用户视频。

## 完成检查

- [ ] 当前官方 Skill 与 CLI 契约优先于案例和旧单体 Skill。
- [ ] 项目视觉来自用户风格真源或本轮明确方向；未把镜头形态偏好误升级成整套品牌皮肤。
- [ ] 候选组件通过确定性、路径和许可证检查。
- [ ] `npx hyperframes check`、渲染和最终帧 QA 有证据。
