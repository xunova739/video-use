# 访谈逐字纸剪产物合同

## 目录

1. 三层事实模型
2. `source_ledger`
3. `paper_edit`
4. `verbatim_audit`
5. 输入适配与时间精度

## 1. 三层事实模型

- `interview_source_ledger.v1`：不可变来源文字、时间、说话人和输入 hash。
- `interview_paper_edit.v1`：主题判断、连续来源区间及其成片顺序。
- `interview_verbatim_audit.v1`：来源一致性、拼接透明度和就绪状态。

口述正文只能由 `source_ref` 编译。`compiled_source_text` 是可丢弃缓存，不是自由编辑字段。

## 2. `source_ledger`

关键字段：

```json
{
  "schema": "interview_source_ledger.v1",
  "source": {
    "id": "interview-01",
    "path": "/absolute/path/subtitle.srt",
    "sha256": "...",
    "input_kind": "subtitle",
    "verification_status": "provided_unverified",
    "approved_by": null,
    "approval_provenance": "none",
    "media_alignment_state": "not_checked",
    "timing_granularity": "segment",
    "paper_edit_ready": true,
    "locate_ready": true,
    "auto_cut_candidate_ready": false,
    "auto_cut_ready": false
  },
  "segments": [
    {
      "id": "seg-0001",
      "source_order": 1,
      "source_text_sha256": "...",
      "text": "我当时真的不知道怎么办。",
      "start": 12.4,
      "end": 15.8,
      "speaker": "嘉宾",
      "word_ids": []
    }
  ],
  "words": []
}
```

状态含义：

- `paper_edit_ready`：文字可作为纸剪来源。
- `locate_ready`：至少有 cue/segment 时间，可回素材定位。
- `auto_cut_candidate_ready`：本地声明人工确认、媒体对齐已验证且存在完整词级时间，可进入外部审批和下游预检。
- `auto_cut_ready`：V1 固定为 false。本地 JSON 中的批准人和复核状态属于自我声明，不能冒充可信签名审批。

## 3. `paper_edit`

每个 `spoken_span` 必须引用一个 segment 内的连续 Python Unicode code-point 范围 `[start_char, end_char)`。V1 不允许一个 span 跨 segment；要跨越就拆成多个 clip。

```json
{
  "schema": "interview_paper_edit.v1",
  "source": {
    "ledger_sha256": "source_ledger.json 文件的 SHA-256",
    "original_sha256": "source_ledger.source.sha256"
  },
  "target": {
    "platform": "short_video",
    "target_duration_s": 180,
    "target_char_count": 900
  },
  "topic": {
    "title": "主题",
    "core_claim": "一句话判断",
    "soul_questions": {
      "audience": "我对谁说",
      "message": "我想说什么",
      "intended_impact": "希望产生什么影响",
      "opposition": "对立观念或阻力"
    }
  },
  "sequence": [
    {
      "id": "clip-001",
      "kind": "spoken_span",
      "source_ref": {
        "segment_id": "seg-0001",
        "segment_text_sha256": "...",
        "start_char": 0,
        "end_char": 13
      },
      "compiled_source_text": "我当时真的不知道怎么办。",
      "purpose": "hook",
      "selection_reason": "真实困境直接进入冲突"
    }
  ],
  "joins": [],
  "editorial_overlay": [],
  "approval": {
    "topic_status": "draft",
    "paper_edit_status": "draft",
    "approved_by": null
  }
}
```

非连续 clip 必须声明 join：

```json
{
  "after_clip_id": "clip-001",
  "before_clip_id": "clip-002",
  "join_types": ["same_answer_cut"],
  "visible_cut_required": true,
  "meaning_shift_review": "approved"
}
```

允许的 `join_types[]`：

- `same_answer_cut`
- `cross_answer`
- `cross_question`
- `cross_source`
- `speaker_change`

每个不连续拼接的 `meaning_shift_review` 默认为 `pending`，即使编辑者认为它属于同一回答也要人工确认。不同说话人的相邻片段必须在数组中同时包含 `speaker_change`；它可以和 `cross_question` 等关系并存。`visible_cut_required` 必须为 `true`，不得把剪接伪装成原本连续的一句话。

## 4. `verbatim_audit`

校验器输出：

- `fail`：存在来源漂移、无效范围、改写、缺 join 或说话人错误。
- `human_review`：机械逐字通过，但存在未批准的语境风险。
- `pass`：机械检查通过，所需语境复审已处理。

`compiled_sequence[]` 是从来源范围重新生成的可读口述轨。下游应消费它和来源锚点，不消费未经校验的自由文本。

`summary.spoken_unit_estimate` 按中文汉字加英文/数字词确定性计数，并给出每分钟 280–300 单位的粗估区间。其 `status` 固定为 `rough_budget_only`，不是 WPS 字数、真实语速或精确成片时长。

只有 `topic_status=approved`、`paper_edit_status=approved` 且 `approved_by` 非空时，审计里的 `approval_declared` 才为 true。满足全部词级条件后只生成 `auto_cut_candidate_ready=true`；可信审批凭证未实现前，`auto_cut_ready` 保持 false。

布局空白和不承担词义的句读标点可在比较时归一化，但来源展示文本保持原样。比较器不做大小写折叠、繁简转换、全半角兼容转换或同音替换；小数点、数字分隔、英文词内连字符和撇号保留。任何汉字、字母、数字或专有名词变化均视为词汇变化。

## 5. 输入适配与时间精度

明确支持：

- 普通 Markdown/TXT 段落；Markdown 标题不导入口述段；
- `[00:01.200-00:04.800] 说话人：正文` 形式的定时 Markdown；
- SRT 和 WebVTT cue；
- 常见 `segments[]`、`utterances[]`、顶层 `words[]` ASR JSON；
- `result/data/output/response` 下的一层常见包装。

未知 JSON 结构必须拒绝。`--time-unit auto` 只对明确时间字段做保守推断，并写 warning；生产任务应尽量显式指定秒或毫秒。

时间精度：

- `none`：只有文字；
- `segment`：只能定位到字幕或 ASR 句段；
- `mixed`：只有部分段落有时间，不能把整份材料标为可定位。
- `word`：所有段落都有可对齐、完整、单调的词 token 时间，但只有人工确认和媒体对齐验证后才能进入自动切点候选。

媒体实际切割时再区分：

- `content_start/content_end`：词或句段证据边界；
- `media_in/media_out`：保留气口、呼吸和情绪的素材边缘。
