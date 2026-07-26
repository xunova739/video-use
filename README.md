<p align="center">
  <img src="static/video-use-banner.png" alt="video-use" width="100%">
</p>

# video-use — 剪辑工作流中枢

`video-use` 是这套剪辑能力的唯一实现仓库：从 ASR、访谈纸剪、真实切割、字幕与动效包装，到选择 HyperFrames、Remotion 或 Manim 的工作台入口，都在这里维护。

把原始素材放进任意项目目录，和 Codex 对话，即可完成从可审阅方案到 `final.mp4` 的流程。它适用于口播、录屏、访谈、教程、混剪与数据驱动视频；产物始终写入素材目录的 `edit/`，不会污染本仓库。

## 剪辑 Skill 地图

| 层级 | 入口 | 负责什么 | 不负责什么 |
|---|---|---|---|
| 素材与镜头资产 | [`skills/eagle-shot-library`](./skills/eagle-shot-library/) | Eagle 入库、迁移验收、单动效拆解、复刻评分、镜头卡回写与复用路由 | 实际时间线剪辑、把 Eagle 当代码仓库 |
| 内容纸剪 | [`skills/interview-verbatim-cut`](./skills/interview-verbatim-cut/) | 访谈主题、原句溯源、逐字纸剪、叙事与语用风险审计 | 真实媒体切割、视觉包装 |
| 媒体执行 | [`SKILL.md`](./SKILL.md) + `helpers/` | ASR、EDL、多素材重排、FFmpeg 切割、字幕时间重算与渲染 QA | 替用户决定访谈主题或品牌叙事 |
| 成片包装 | [`skills/talking-head-video-polish`](./skills/talking-head-video-polish/) | 字幕视觉、信息卡、画中画、动效、BGM/SFX 与成片验收 | 改写原话或替代媒体执行 |
| 数学/图解动效 | [`skills/manim-video`](./skills/manim-video/) | 可复用 Manim 场景与渲染规则 | 主剪辑时间线 |
| 项目型工作台 | [`skills/cyxj-hyperframes-workbench`](./skills/cyxj-hyperframes-workbench/) / [`skills/cyxj-remotion-starter`](./skills/cyxj-remotion-starter/) | 选择和启动完整 HyperFrames 或 Remotion 工程 | 把第三方工作台拆成无依赖的散装 skill |

当 Eagle 是素材真源时，默认主线是：`eagle-shot-library → interview-verbatim-cut → video-use → talking-head-video-polish`。不需要建库或镜头复用时可直接从纸剪/媒体执行开始。只有明确需要完整 React 视频工程时才转到 Remotion starter；只有需要官方 HyperFrames 组件、案例或项目工作台时才转到 HyperFrames workbench。两者是可选执行器，不会因为安装了本仓库就被默认启用。

> 上游 `browser-use/video-use` 提供通用执行基础；本仓库保留其 MIT 许可证，并维护面向中文口播、访谈与本地工作台的扩展。

## What it does

- **Cuts out filler words** (`umm`, `uh`, false starts) and dead space between takes
- **Auto color grades** every segment (warm cinematic, neutral punch, or any custom ffmpeg chain)
- **30ms audio fades** at every cut so you never hear a pop
- **Burns subtitles** in your style — 2-word UPPERCASE chunks by default, fully customizable
- **Generates animation overlays** via [HyperFrames](https://github.com/heygen-com/hyperframes), [Remotion](https://www.remotion.dev/), [Manim](https://www.manim.community/), or PIL — spawned in parallel sub-agents, one per animation
- **Self-evaluates the rendered output** at every cut boundary before showing you anything
- **Persists session memory** in `project.md` so next week's session picks up where you left off

## Setup prompt

Paste into Claude Code, Codex, Hermes, Openclaw, or any agent with shell access:

```text
Set up https://github.com/xunova739/video-use for me.

Read install.md first to install this repo, wire up ffmpeg, register the skill with whichever agent you're running under, and set up a hosted ASR key. Prefer Doubao for Chinese口播/视频复盘; ElevenLabs Scribe is the fallback. Then read SKILL.md for daily usage, and always read helpers/ because that's where the editing scripts live. After install, don't transcribe anything on your own — just tell me it's ready and wait for me to drop footage into a folder.
```

The agent handles the clone, dependencies, skill registration, and prompts you once for the ASR key if no usable key is already configured.

Then point your agent at a folder of raw takes:

```bash
cd /path/to/your/videos
claude    # or codex, hermes, etc.
```

For always-on editing from your own VPS or Telegram, run the agent through [Browser Use Box](https://browser-use.com/bux). [Watch the 15-second demo](https://www.tiktok.com/@browser_use/video/7639824093721758989).

And in the session:

> edit these into a launch video

It inventories the sources, proposes a strategy, waits for your OK, then produces `edit/final.mp4` next to your sources. All outputs live in `<videos_dir>/edit/` — the skill directory stays clean.

## Manual install

If you'd rather do it by hand:

```bash
# 1. Clone and register the central video skill repository
git clone https://github.com/xunova739/video-use ~/Developer/video-use
ln -sfn ~/Developer/video-use ~/.claude/skills/video-use        # Claude Code
# ln -sfn ~/Developer/video-use ~/.codex/skills/video-use       # Codex

# Optional: expose the specialized entries individually to Codex
ln -sfn ~/Developer/video-use/skills/interview-verbatim-cut ~/.codex/skills/interview-verbatim-cut
ln -sfn ~/Developer/video-use/skills/talking-head-video-polish ~/.codex/skills/talking-head-video-polish
ln -sfn ~/Developer/video-use/skills/eagle-shot-library ~/.codex/skills/eagle-shot-library
ln -sfn ~/Developer/video-use/skills/cyxj-hyperframes-workbench ~/.codex/skills/cyxj-hyperframes-workbench
ln -sfn ~/Developer/video-use/skills/cyxj-remotion-starter ~/.codex/skills/cyxj-remotion-starter

# 2. Install deps
cd ~/Developer/video-use
uv sync                         # or: pip install -e .
brew install ffmpeg             # required
brew install yt-dlp             # optional, for downloading online sources

# 3. Add your ASR key
cp .env.example .env
$EDITOR .env                    # DOUBAO_API_KEY=... preferred; ELEVENLABS_API_KEY=... fallback
```

## Optional workbenches: HyperFrames and Remotion

The two workbench skills are centralised here, but the runnable third-party projects deliberately remain separate. Their `kit`/`template`/CLI/QA files have relative-path contracts and must not be copied one file at a time.

```bash
# HyperFrames: use its current official project-level skills and CLI
git clone https://github.com/chenyuxiaojin/cyxj-hyperframes ~/Developer/cyxj-hyperframes
npx hyperframes init /path/to/video-project --example blank

# Remotion: keep the complete starter project closure intact
git clone https://github.com/chenyuxiaojin/cyxj-remotion-starter ~/Developer/cyxj-remotion-starter
cd ~/Developer/cyxj-remotion-starter/template
npm ci
npm run typecheck
```

For a final Remotion render, start with `--concurrency=1` on this machine and run the starter's still-frame QA. For HyperFrames, run `npx hyperframes check` in the generated project. Read the corresponding skill in [`skills/`](./skills/) before invoking either engine.

## How it works

The LLM never watches the video. It **reads** it — through two layers that together give it everything it needs to cut with word-boundary precision.

<p align="center">
  <img src="static/timeline-view.svg" alt="timeline_view composite — filmstrip + speaker track + waveform + word labels + silence-gap cut candidates" width="100%">
</p>

**Layer 1 — Audio transcript (always loaded).** One hosted ASR call per source gives word-level timestamps; the helper prefers Doubao ASR for Chinese material when `DOUBAO_API_KEY` is set, and can fall back to ElevenLabs Scribe. All takes pack into a single ~12KB `takes_packed.md` — the LLM's primary reading view. A Tongyi Tingwu SRT may be imported with `skills/talking-head-video-polish/scripts/tingwu_srt_bridge.py` as a segment-level review source and compared with normalized ASR JSON, but it never becomes a word-level cut source automatically.

```
## C0103  (duration: 43.0s, 8 phrases)
  [002.52-005.36] S0 Ninety percent of what a web agent does is completely wasted.
  [006.08-006.74] S0 We fixed this.
```

**Layer 2 — Visual composite (on demand).** `timeline_view` produces a filmstrip + waveform + word labels PNG for any time range. Called only at decision points — ambiguous pauses, retake comparisons, cut-point sanity checks.

> Naive approach: 30,000 frames × 1,500 tokens = **45M tokens of noise**.
> Video Use: **12KB text + a handful of PNGs**.

Same idea as browser-use giving an LLM a structured DOM instead of a screenshot — but for video.

## Pipeline

```
Transcribe ──> Pack ──> LLM Reasons ──> EDL ──> Render ──> Self-Eval
                                                              │
                                                              └─ issue? fix + re-render (max 3)
```

The self-eval loop runs `timeline_view` on the _rendered output_ at every cut boundary — catches visual jumps, audio pops, hidden subtitles. You see the preview only after it passes.

## Design principles

1. **Text + on-demand visuals.** No frame-dumping. The transcript is the surface.
2. **Audio is primary, visuals follow.** Cuts come from speech boundaries and silence gaps.
3. **Ask → confirm → execute → self-eval → persist.** Never touch the cut without strategy approval.
4. **Zero assumptions about content type.** Look, ask, then edit.
5. **12 hard rules, artistic freedom elsewhere.** Production-correctness is non-negotiable. Taste isn't.

See [`SKILL.md`](./SKILL.md) for the full production rules and editing craft.
