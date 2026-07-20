# 口播视频声音设计与 SFX 路由

目标：把声音当作镜头语言的一部分。每个 SFX 必须绑定真实语音词点、可见动作或明确状态变化，并在最终成片里验证可听性；不能只把文件放进时间线就称为完成。

## 职责边界

- `talking-head-video-polish` 负责：判断哪里需要声音、对齐真实词点、保护对白、组织局部样片和最终验收。
- `@sfx-library` 负责：提供常用、可复用的短音效。真源为 `/Users/xunova/编程Agent中心/skills-hub/projects/数据资产/huashu-design/assets/sfx/`；详细索引查同级 `references/sfx-library.md`，不要在本 Skill 复制 37 个文件。
- `@audio-jingle` 负责：当本地库没有合适音色时，生成定制 impact、whoosh、foley、ambience 或反馈音。生成结果仍需校准响度、裁尾和试听。
- HyperFrames、Remotion 或 FFmpeg 负责：把声音按 Cue Sheet 放入最终时间线。引擎不替代声音判断。

优先级：`本地已验证素材 -> 本地素材轻处理/叠层 -> @audio-jingle 生成缺口 -> 有明确授权的外部素材`。

## 先判断声音功能

| 功能 | 常见画面 | 术语/候选声音 |
|---|---|---|
| 运动预告 | 字、卡片、镜头快速进入 | `whoosh` / `swish` / `pass-by` |
| 重量落点 | 关键词砸下、数字冲击、盖章 | `impact` / `hit` / `thud` / `slam` |
| 精确交互 | 点击、选择、吸附、切换 | `click` / `tick` / `snap` / `tap` |
| 状态反馈 | 成功、失败、完成、通知 | `chime` / `success` / `error tone` / `notification` |
| 过渡蓄力 | 章节切换、结果即将出现 | `riser` / `swell` / `build` |
| 戛停强调 | 反转、留白、重大判断 | `drop` / `downer` / 短静音 |
| 真实质感 | 纸张、键盘、桌面、脚步 | `foley` / `room tone` / `ambience` |

同一 Cue 默认最多两层：一层表达运动，一层表达落点。三层以上必须说明每层的独立作用。

## 常见视觉到声音的映射

- `ImpactKeyword / CenterSlamWord`：whoosh 提前 1-2 帧，dry impact 在落地帧或后 1 帧。
- `NumericPunch`：短促 whoosh + 能在手机扬声器听见的中频 knock；低频只提供重量，不能单独承担可听性。
- `TopicStrap / LowerThird`：soft whoosh + card snap，避免电影预告式重击。
- `ProgressiveList`：只在决定性项目使用 tick/snap，不给每一行都配声音。
- `EvidenceWithPiP`：界面确有点击或状态变化时才用 click/feedback；真实证据优先保留其原声。
- `EditorialChapter`：章节必要时用短 riser 或 restrained hit；普通章节不要每次都用同一套预告片音效。

## Motion Cue Sheet

一条 Cue 的主对象是：**一个真实语音重音或叙事节点 + 一个视觉落点 + 一组声音动作**。

```json
{
  "version": 1,
  "duration_s": 263.0,
  "cues": [
    {
      "id": "industry-pressure",
      "trigger": {"text": "有些压抑", "time_s": 56.0},
      "information_function": "emotional-impact",
      "visual": {"event": "impact-keyword", "landing_time_s": 56.0},
      "sounds": [
        {"kind": "whoosh", "source": "library", "asset": "transition/whoosh-fast.mp3", "offset_frames": -2, "gain_db": 0},
        {"kind": "impact", "source": "library", "asset": "impact/drop-thud.mp3", "offset_frames": 0, "gain_db": 0}
      ],
      "qa": {
        "window_start_s": 53.0,
        "window_end_s": 60.0,
        "devices": ["headphones", "desktop-speaker", "phone-speaker"],
        "dialogue_priority": true
      }
    }
  ]
}
```

`gain_db: 0` 只是待校准起点，不代表可以直接交付。先运行：

```bash
python3 scripts/sfx_cue_audit.py cues.json \
  --library-root /Users/xunova/编程Agent中心/skills-hub/projects/数据资产/huashu-design/assets/sfx \
  --fps 30 --measure-assets
```

## 同步规则

- 点击、焦点切换、吸附：声音峰值与视觉状态切换同帧，误差不超过 1 帧。
- whoosh：通常提前 1-2 帧，给运动提供心理预期。
- impact/thud：通常同帧或后置 1 帧，体现物体落地。
- riser：终点必须落在章节或结果出现帧，不能只按固定时长随意铺设。
- 不把 Cue 放在段落起点代替真实词点；以逐词 ASR、波形和实际口型共同确认。
- 遇到“铺垫语 + 核心数字/关键词”（如“一个月只休 + 四天”）时，按语义分层：铺垫文字可随前半句先出现，核心大字不得提前泄露，必须到核心词的逐词 ASR 起点才首次可见；whoosh 最多提前 1-2 帧，snap/impact 与核心词首次可见帧对齐。

## 对白优先混音

- 先把对白处理清楚，再加入 SFX，最后决定是否需要 BGM。
- 不对所有 SFX 使用同一个固定 EQ。whoosh/click、低频 impact、foley 的频谱作用不同。
- 不把所有 impact 一律高通到 800Hz；这会丢掉重量。需要手机外放兼容时，叠加短中频 knock 或 transient，而不是只提高超低频音量。
- BGM 应在人声出现时 duck；SFX 也不能遮盖关键词的辅音和尾字。
- 素材自身峰值不能代表混入对白后的可听性。先检查素材差异，再按真实混音逐 Cue 自动化增益。
- 同一时间默认最多两个 SFX；重要 impact 前后保留短暂声音空间。
- 最终响度可把 `-14 至 -16 LUFS integrated、True Peak <= -1 dBTP` 作为网络视频起始基线，但平台规范和原始对白优先；不要只为了追数字压平动态。

## 无对白蒙太奇的连续性

删除旁白后的参数速览、证据蒙太奇或章节桥段，可以没有人声，但不能因为 BGM 和 SFX 过低而主观上像音轨损坏。至少分别测量蒙太奇前、蒙太奇内、蒙太奇后的最终编码音频，并保存 `mean / peak` 或同等响度证据。

- 若蒙太奇相对前后对白突然下降约 `8 dB` 以上，先按事故排查；只有导演明确要求的戛停留白才可例外。
- 修复优先使用局部 BGM 自动化、短章节声床和少量语义 foley，不恢复已批准删除的旁白，不用 TTS 填空。
- BGM 提升必须有约 `150—300 ms` 的进入和退出坡度，不能整片一起抬高。
- 无对白段仍按画面分拍：运动声说明进入，落地声说明完成；普通卡片不逐张 click。
- 最终以包含前后对白的局部探针判断连续性，不能只试听孤立的 BGM 或 SFX 源文件。

## 增益契约与迁移

`gain_db` 必须表示素材进入混音器前的真实增益，不允许渲染代码再偷偷统一减去或加上一个未写入 Cue Sheet 的常数。素材源峰值差异要通过测量、素材归一化或逐素材校准解决，不能靠隐藏偏移掩盖。

如果修正旧工程中的增益公式：

1. 先记录旧公式和每条 Cue 的有效实际增益；
2. 修改公式时同步迁移未返修 Cue 的配置，使其实际响度保持不变；
3. 只对本次明确返修的 Cue 重新定标；
4. 重新输出最轻、最重、对白叠加和无对白蒙太奇探针；
5. 不得把公式修正等同于“全片所有音效统一放大”。

## 局部样片与验收

全片渲染前，为每类高风险 Cue 输出前后约 5 秒样片，至少覆盖：

1. 最轻的 click/snap。
2. 最重的 impact。
3. 有对白时的 whoosh。
4. 有 BGM、对白和 SFX 三层同时存在的节点。

每个样片依次检查：

- 画面动作是否明显，声音是否与动作属于同一个 beat。
- 对白每个字是否仍清楚，特别是 Cue 触发词本身。
- 耳机是否不过响、不偏一侧、无过长混响。
- 电脑扬声器是否能听见轻音效。
- 手机外放是否仍能感到 impact；若只剩低频而听不见，增加中频瞬态而不是盲目加总音量。
- 最终文件是否真的包含音轨，峰值是否削波，声音尾巴是否被切断。

只有三类设备都通过，才能在汇报里说“音效已完成”。如果无法取得手机试听条件，明确写“手机外放未验证”，不得推定通过。

## 失败模式

- 写了 8 个 Cue，但所有素材都在对白下方听不见。
- 视觉只是淡入，声音却用了重击，视听语义不一致。
- 只在时间线段首加声音，没有对齐“14 小时”“有些压抑”等真实重音词。
- 低频 impact 在耳机里有重量，手机外放完全消失。
- 每张卡、每行字都加 click，形成提示音疲劳。
- 直接复用素材默认音量，忽略本地库素材峰值差异。
- 只检查波形、工程配置或命令成功，没有试听最终编码文件。
- 无对白蒙太奇虽然存在 BGM 和四五条 SFX，但最终成片比前后对白突然低十几 dB，主观上仍像完全静音。
- Cue Sheet 写 `gain_db: -20`，渲染器又暗中减去 `5 dB`，导致配置值与实际增益不一致。
- 修正隐藏增益偏移后没有迁移旧 Cue，使全片原本合格的 SFX 同时变响。
