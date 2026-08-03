---
name: vox-video-prompt-generator
description: 将中文口播、字幕或旁白按语义完整且单镜头不超过 10 秒拆分，设计 Vox 风格立体纸艺拼贴 MG 镜头，并生成图像与图生视频提示词。用户提到 Vox 风格、纸艺拼贴、口播分镜、图生视频提示词、逐镜头提示词或希望在保持画面质量时减少重复 Token 时使用。
---

# Vox Video Prompt Generator

把中文口播转换为可执行的逐镜头设计。默认采用“模型写变量、脚本展开固定模板”的两阶段方式：模型把判断力用在语义和运动设计上，固定风格文本由脚本无损注入，避免每个镜头重复生成同一大段模板。

## 先选交付模式

- **规划模式（默认）**：输出分段总览和 `shot-plan.json`。适合审稿、镜头选择、Remotion 复刻和继续迭代，Token 最省。
- **完整提示词模式**：先生成 `shot-plan.json`，再运行 `scripts/render_prompts.py` 展开成可直接复制的完整图像/视频提示词。
- **局部模式**：用户只要某一段、图像提示词或视频提示词时，只处理所需部分。

用户明确要求“完整提示词、可直接复制、给图像/视频模型使用”时使用完整提示词模式；否则不要在对话里重复展开锁定模板。

## 工作流

纯旁白、无人物出镜、需要全片连续物件动效时，同时读取 `../talking-head-video-polish/rules/pure-narration-vox-director-gates.md`。该场景不生成主持人或人物工作画面；镜头计划必须包含物件交接、屏幕文字语言和最终 QA 字段。

### 1. 解析输入

- 保留事实、原意、语气和叙事顺序，不擅自扩写观点。
- 有音频、字幕时间码或明确语速时，以真实时长为准。
- 只有文本时按中文正常解说约 4 个汉字/秒估时，标点不计；时长标记为“预计”。
- 已提供的品牌色、比例、人物和标识是硬约束；未提供时直接使用本 Skill 的纸艺风格，不为了默认项反问。

### 2. 拆分口播

- 每镜硬上限 10.0 秒，优先 6–9 秒。
- 先按句号、问号、感叹号、分号拆；其次按完整主谓、因果或转折边界拆。
- 不拆散专名、数字和单位、固定搭配、因果连接词与后句。
- 超长单句在从句或并列边界拆分；只有为保持独立语义时才补短主语，并明确标注。
- 过短且不能独立理解的句子与相邻句合并，但合并后仍不超过 10 秒。

### 3. 设计每镜

每镜先确定一个视觉主命题，再写空间和动作。不要先堆元素。

- 一个镜头只有一个视觉中心和一套连续运镜。
- 使用复古印刷拼贴、黑白半调人物、大号数字、印刷颗粒和实体纸片纵深。
- 禁止光滑塑料、写实 3D CG、霓虹科幻或模板外材质。
- 新增文字只来自口播中必须上屏的关键词、标题或数据；默认不新增文字。
- 中文旁白和中文受众的解释性卡片、流程节点、阶段名和状态词默认使用中文。英文只保留官方专名、代码、命令、单位、原始引用或用户批准的双语内容；其余英文必须给中文释义。
- 动态覆盖入场、主体动作、视差/运镜和最终落点；信息落定后留出可读停顿。
- 音效必须对应可见动作；无背景音乐、无旁白配音。

### 4. 输出紧凑计划

先输出分段总览，再输出下面结构的 JSON。JSON 是后续生成、复刻和质检的单一输入，不要把锁定模板复制进 JSON。

```json
{
  "title": "项目名",
  "shots": [
    {
      "id": "01",
      "narration": "口播原文",
      "estimated_seconds": 7.5,
      "visual_thesis": "一个清晰的视觉主命题",
      "scene_family": "本镜的信息母版与视觉家族",
      "enter_object": "从上一镜接入的物件",
      "hero_action": "本镜唯一主动作",
      "exit_object": "带到下一镜的物件",
      "screen_text": ["所有准确上屏文字"],
      "screen_text_language": "zh-CN / source-quote / code / bilingual-approved",
      "caption_policy": "show / shorten / hide-during-evidence",
      "reuse_mode": "reuse-code / borrow-motion / new-build / not-suitable",
      "image_requirements": "静态关键帧可见的背景、前中后景、主体关系、运镜起止构图与关键状态",
      "motion": "按发生顺序描述连续动作、单套运镜、视差与最终落点",
      "sfx": "只写与可见动作对应的拟物环境音效",
      "qa_frames": ["first-visible", "landing", "settled", "transition-mid"]
    }
  ]
}
```

### 5. 先匹配个人镜头目录

若用户已有个人镜头目录，先把紧凑计划交给确定性检索，不让模型反复读取全部镜头卡：

```bash
python3 scripts/build_recommendation_index.py \
  --catalog /absolute/shot-library-site/catalog.json \
  --a-roll-catalog /absolute/video-catalog/A-roll/entries.json \
  -o /absolute/shot-plans/recommendation-index.json

python3 scripts/recommend_shots.py shot-plan.json \
  --catalog /absolute/shot-library-site/catalog.json \
  --a-roll-catalog /absolute/video-catalog/A-roll/entries.json \
  --index /absolute/shot-plans/recommendation-index.json \
  --top 3 -o shot-recommendations.json

python3 scripts/recommend_shots.py shot-plan.json \
  --catalog /absolute/shot-library-site/catalog.json \
  --a-roll-catalog /absolute/video-catalog/A-roll/entries.json \
  --index /absolute/shot-plans/recommendation-index.json \
  --top 3 --format handoff -o shot-handoff.json
```

索引预先压缩检索字段，并锁定 B-roll 与 A-roll 目录的 SHA-256。目录没有变化时，
确定性脚本读取索引并只把 Top-N 推荐结果交回模型；模型不读取索引本体、完整目录、
全部镜头卡或源码。目录变化但索引未重建时脚本会明确报过期，不会继续返回看似合理
但已经失效的推荐。没有索引时仍可直接检索原目录，方便首次使用和排错。

默认只返回达到可靠阈值、同时具有 Composition 与实现 commit 的可执行镜头，并附带
稳定 slug、匹配依据、推荐故事和可编辑参数。参考型但没有代码的镜头不进入默认推荐。
提供 A-roll 目录时，同时读取 `entries` 中已经验证的 ready 工作台和
`pendingInputs` 中带 Composition 与实现 commit 的模板；ready 结果优先，普通人物原片
不会被误当成可执行组件。`template-ready` 结果必须同时返回 `required_files` 和
`next_action`，缺少真实人物输入时只能用于构图，不得伪装成最终 A-roll。推荐输出还会
记录目录和索引哈希，便于后续判断旧结果是否需要重算。
整段口播需要继续交给模型或实现 Agent 时，优先读取 `--format handoff` 的结果：
每镜只保留首选候选的完整 Composition、实现 commit、可编辑参数和复用依据，其他
候选只保留 slug、标题、分数、角色和可用状态；同时携带上一镜退出物、本镜接入物、
主动作和下一镜接入物。这样仍能判断连续性与替换范围，但不会为每个备选重复展开长故事。
完整 `shot-recommendations.json` 继续作为本地审计证据保存，不默认塞入模型上下文。
确认首选后才完整读取该镜头卡和源码，保留已经调校的缓动、时值、遮罩时机与
已知坑，只替换内容变量。无可靠匹配时才进入新镜头设计。这个顺序吸收了
Video Shot Library 的稳定 ID、可执行状态、搜索和控件协议，同时保持 Eagle 与本地
代码仍是个人资产真源。

### 6. 需要完整提示词时再展开

把 JSON 保存为文件，然后运行：

```bash
python3 scripts/render_prompts.py shot-plan.json -o prompts.md
```

脚本会从 `references/prompt-templates.md` 注入固定模板、校验时长和禁用词，并生成完整 Markdown。不要让模型手工重复模板；这样既减少 Token，也避免模板漂移。

### 7. 自检

- 每镜不超过 10 秒且可独立理解。
- 图像与视频使用同一主体、空间关系、数据和运镜。
- 每镜只有一个视觉中心，动作量符合时长。
- 纸片层次、浅景深和印刷材质明确，不是扁平 PPT 或光滑 CG。
- 未凭空增加事实、品牌、人物、数据或文字。
- 没有因缺少人物主轨而生成主持人、人物背影或办公室工作场景；原始证据中的头像只保留在证据内部。
- 中文项目不存在未获豁免的全英文解释卡；`screen_text` 已逐项列出并完成语言审计。
- 连续三个镜头没有只用同一几何模板换标题；重要镜头的 `enter_object` 与 `exit_object` 能形成可执行的物件接力。
- 镜头库候选已明确区分 `reuse-code`、`borrow-motion`、`new-build` 和 `not-suitable`，没有把参考缩略图伪装成可直接复用组件。
- 没有“切到、蒙太奇、多镜头”等破坏一镜到底的词。
- 音频只有与画面对应的拟物音效，无配乐、无人声。
- 有个人镜头目录时，已先运行紧凑推荐；只读取入选镜头卡，没有把全部目录和长模板塞进上下文。

## 何时读取参考文件

只有在以下情况完整读取 [references/prompt-templates.md](references/prompt-templates.md)：

1. 用户要完整可复制提示词；
2. 需要修改风格母版；
3. 校验展开脚本的输出。

仅做分段、选镜或 Remotion 复刻时，不加载长模板；使用本文件里的质量约束即可。
