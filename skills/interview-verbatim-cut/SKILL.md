---
name: interview-verbatim-cut
description: Plan and validate source-traceable interview paper edits from Markdown transcripts, timed subtitle files (.srt/.vtt), or common ASR JSON. Use for 访谈剪辑、逐字稿剪辑、纸剪、主题拆分、叙事提炼、课程学员回访、客户案例、品牌证言、灵魂四问、钩子与结尾选择、原句溯源、字幕找片段、语用风险、多人访谈重排, especially when the user requires 不改一句话、不补录、不转述、不意译 and only allows 取舍、重排、拼接、切段、节奏编排. Do not use as the final media renderer or visual-packaging skill; after approval, hand the anchored paper edit to video-use for cutting/EDL and talking-head-video-polish for captions, cards, and picture-in-picture.
---

# Interview Verbatim Cut

把访谈内容判断与确定性来源校验分开：模型负责主题、结构和取舍；脚本负责证明每一段口述都来自给定字幕或 ASR。

## 输入路由

| 输入 | 能做到 | 不能声称 |
|---|---|---|
| 无时间码 `.md/.txt` | 主题、灵魂四问、逐字纸剪 | 精确视频定位或自动切点 |
| 带时间码 `.md`、SRT、VTT | 上述能力 + 字幕段定位 | 没有词级证据时的逐词切点 |
| ASR JSON，只有 segment/utterance 时间 | 上述能力 + 句段定位 | 词级时间精度 |
| 人工确认的词级 ASR JSON | 上述能力 + 候选精确切点 | 本地 JSON 不能证明可信审批，因此不直接宣称自动切割就绪 |

把 ASR 当定位索引，不当不可质疑的音频真相。用户给了字幕时先导入字幕，不重复转写。只有缺少字幕且用户提供媒体时，才按项目规则调用 `video-use/helpers/transcribe.py --provider auto` 生成待校对 ASR。

## 必读与按需读取

- 开始主题规划或纸剪前，读取 [references/methodology.md](references/methodology.md)，取得灵魂四问、候选主题、结构和红线。
- 处理课程学员回访、客户案例、品牌证言或一句原话可能造成非预期暗示时，读取 [references/narrative-framing-and-pragmatic-risk.md](references/narrative-framing-and-pragmatic-risk.md)。
- 创建或校验 JSON 产物前，读取 [references/artifact-contract.md](references/artifact-contract.md)，取得字段、就绪状态和拼接规则。
- 需要起草产物时，复制 [assets/templates/topic-plan.md](assets/templates/topic-plan.md) 和 [assets/templates/paper-edit.json](assets/templates/paper-edit.json)，不要从零发明格式。

在项目 `edit/project.md` 记录当前门槛：`0 边界 → 1 主题 → 2 冗余纸剪+候选核验 → 3 三轮复审 → 4 钩子结尾 → 5 最终逐字核验 → 6 下游交接`。一轮只推进一个门槛；主题未批准时不生成多个完整成片稿，纸剪未批准时不交给真实媒体切割。

## 核心流程

### 1. 建立不可变来源台账

运行：

```bash
python3 scripts/import_transcript.py INPUT \
  --output work/source_ledger.json \
  --declared-source provided
```

- 对 `.json` ASR 使用 `--declared-source asr`；人工逐条确认且抽查媒体对齐后，才用 `--declared-source human-approved --approved-by NAME --media-alignment verified` 重新导入。
- 时间单位不明确时保留 `--time-unit auto` 并查看 `summary.warnings`；明确为毫秒时显式传 `--time-unit milliseconds`。
- 导入后不覆盖原文件，不直接修改 `segments[].text`。错别字修正另建 correction ledger；V1 的来源台账仍保留原字面。
- 若脚本拒绝未知 JSON 结构，先检查字段并为具体 ASR 增加 adapter，不让模型猜时间单位和层级。

### 2. 规划主题与灵魂四问

对完整台账生成 3–8 个互不重复的候选主题。每个主题必须包括：

1. 我对谁说？
2. 我想说什么？
3. 希望对什么人产生什么影响？
4. 我的对立面是谁或是什么阻力？

同时列出支持该主题的 `segment_id`、情绪/冲突证据、潜在钩子、风险和预计可剪时长。对立面可以是观念、惯性、误区或制度阻力，不凭空制造人物敌意。

按 `references/methodology.md` 的八维标准给每个主题 0–5 分，每项必须带来源证据；分数只用于比较，不代替编辑判断。

让用户选择主题；若用户明确授权代选，说明选择依据并继续。冻结候选片段池后再做版本 PK，避免不同版本偷偷更换证据。

### 3. 生成冗余纸剪

- 初稿目标取最终时长或字数的约 1.3–1.7 倍，给人工删减留余量。
- 只允许选择连续来源区间；删除句中内容时拆成多个 `spoken_span`。
- 重排通过 `sequence[]` 顺序表达，不重写来源文字。
- 主题、小标题、段落目的、封面文案和 CTA 进入 `editorial_overlay[]`，绝不混进入口述轨。
- 每个不连续片段之间写 `joins[]`，并设置 `visible_cut_required=true`。`join_types[]` 可同时记录 `speaker_change` 与 `cross_question` 等关系；所有不连续拼接默认要求人工语义复审。

使用定位器把候选原句变成稳定锚点：

```bash
python3 scripts/locate_quote.py \
  --ledger work/source_ledger.json \
  --quote '候选原句' \
  --json
```

若出现多个匹配，结合说话人、时间码和上下文选择正确 `segment_id`，不要只取第一条。

### 4. 机械验证逐字性

运行：

```bash
python3 scripts/validate_paper_edit.py \
  --ledger work/source_ledger.json \
  --paper-edit work/paper_edit.json \
  --output work/verbatim_audit.json
```

必须修复所有 error：来源 hash 漂移、字符范围无效、新增或替换词、缺少拼接声明、说话人伪合并。`cross_answer`、`cross_question`、`cross_source` 即使文字全部匹配，也要保留 context review；脚本不替代编辑伦理判断。

`verbatim_audit.summary.spoken_unit_estimate` 由脚本按“中文汉字 + 英文/数字词”计算。无时间码时可用每分钟 280–300 单位做粗稿预算，但 `status=rough_budget_only`，不得当成真实语速、WPS 字数或精确成片时长。

### 5. 做三轮结构复审

对已通过逐字校验的版本分三轮复审：

1. **删减轮**：删掉不服务主线、重复解释或没有证据增量的片段。
2. **传播压力测试轮**：回答“这个版本为什么可能没人看”，检查钩子过慢、冲突不清、只有观点没有细节、情绪证据不足和结论透支。
3. **结构终审轮**：以“环环相扣，从一而终”检查因果、转折、递进、主语与回扣。

每轮都记录“保留 / 删除 / 调序 / 原因”。若本轮没有发现新问题，记录证据并停止机械迭代，不重复问“还能不能优化”。

终审具体检查：

- 段落层次、目的和逻辑关系是否明确？
- 是否围绕同一个主题并服务灵魂四问？
- 是否存在偏离主线、重复解释或无效铺垫？
- 钩子是否来自真实原话？结尾是否形成回应、余味或互动？
- 观众是否能逐步代入？跨段拼接是否改变原意？
- 情绪标记是否来自字幕、ASR audio event、媒体观察或人工标注，而不是纯文字猜测？

修改时只调整 `sequence[]`、字符范围、joins 和 editorial metadata；不要手改编译出的口述正文。

主体稳定后，再从冻结片段池选择 3–8 个真实原话钩子与结尾候选，标注停留力、主题一致性和上下文误导风险。任何删减、调序或换句后都重跑 `validate_paper_edit.py`；门槛 5 必须以最终顺序的审计结果为准。

### 6. 人工批准与下游交接

只有以下条件满足后才交给下游：

- 主题已选定；
- `verbatim_audit.summary.verdict` 为 `pass`，或所有 human review 已明确批准；
- 用户已查看可读纸剪稿；
- 有时间证据时才承诺定位或切点精度。

交接边界：

- 真实媒体切割、多素材重排、EDL、字幕时间重算和渲染 → `video-use`。
- 字幕视觉、信息卡、画中画、动效和最终 MP4 QA → `talking-head-video-polish`。
- 本 Skill 不直接把未批准纸剪渲染成成片。
- 交接说明必须携带 `source_ledger` 路径与 hash、`paper_edit` 路径与 hash、`verbatim_audit` 路径、批准人/批准状态，并显式设置 `verbatim_locked=true`。该锁在下游只允许切点、顺序、断行和视觉排版变化，不允许顺句、替换、删词或让 ASR 静默覆盖批准文本。

## 不可突破的红线

- 不改一句话、不补录、不转述、不意译。
- 不把标题、小标题、总结、连接词或 CTA 伪装成嘉宾原话。
- 不把两个来源都存在的句子，伪装成原本连续说出的一句话。
- 不把 cue/segment 时间冒充 word 时间，不给无时间码 Markdown 编造时间码。
- 不让 ASR 结果静默覆盖用户确认字幕或原始媒体。
- 不自动删除口头禅、停顿、哭笑、呼吸和重复；它们可能承担情绪与节奏功能。

## 完成检查

- [ ] 原始输入和 hash 已保存，来源文字未被覆盖。
- [ ] 每个候选主题都有灵魂四问和来源证据。
- [ ] 每个 `spoken_span` 都有 segment hash 与连续字符范围。
- [ ] 每个非连续组合都有显式 join。
- [ ] 口述轨与编辑文字已分开。
- [ ] 逐字校验无 error，语义风险已人工处理。
- [ ] 输出明确标注 `paper_edit_ready`、`locate_ready`、`auto_cut_candidate_ready`；V1 的 `auto_cut_ready` 固定为 false，交给外部人工批准或下游预检。
- [ ] 下游收到的是已批准的来源锚点，而不是一份失去出处的纯文字稿。
- [ ] 下游交接保留来源与纸剪 hash，并带有 `verbatim_locked=true`。
