# 关键词大字与延迟揭示

用途：处理访谈和口播里的 Hero Type、数字冲击、关键词砸字及先后出现。主题提炼、内容取舍和叙事风险交给 `interview-verbatim-cut`。

## 专业模型

把“一个月只休 → 4天”这类设计理解为 `StagedKeywordPunch`：

```text
语义铺垫 setup
→ 控制信息延迟 controlled withholding
→ 核心词逐词同步揭示 word-level reveal
→ 视听共同落点 multimodal payoff
→ 稳定阅读停留 hold
```

- **语义铺垫 / information priming**：先给范围、关系或问题，让观众知道接下来要等什么。
- **微型好奇缺口 / micro curiosity gap**：暂不显示核心答案，制造很短的预期，不依赖夸张悬念。
- **渐进式信息披露 / progressive disclosure**：信息按理解顺序出现，不是一帧把结论全部铺开。
- **逐词语义同步 / word-level semantic sync**：核心字首次可见帧对齐真实说话起音，不对齐整句结尾或章节段首。
- **视听一致 / audiovisual congruence**：视觉冲击、重音和 snap/impact 指向同一个语义节点。
- **语义回报 / semantic payoff**：核心词出现时关闭前面的预期，让注意力收束。
- **记忆锚点 / memory anchor**：最终保留给观众的一组数字、短语或判断。

## 时序协议

先从逐词 ASR 和波形记录：

```json
{
  "component": "StagedKeywordPunch",
  "setupText": "一个月只休",
  "keywordText": "4天",
  "setupStart": 10.80,
  "keywordWordStart": 11.84,
  "whooshLeadFrames": 2,
  "impactFrame": 0,
  "holdAfterSettle": 1.6
}
```

执行规则：

1. `setupText` 随前半句出现，只建立问题，不提前显示答案。
2. `keywordText` 在核心词起音帧才首次可见；不以整句说完、字幕结束或章节起点代替。
3. whoosh 最多提前 1-2 帧，snap/impact 与核心词首次可见帧或明确落地帧对齐。
4. 入场动画不算阅读时间；稳定后保留 hold。
5. 字幕保留原话，大字只承载记忆锚点，不机械复读整句。

## Hero Type 视觉纪律

- 1080p 横屏访谈的大字先从约 280-420px 光学字高试排；真正的 Hero Type 应成为落地帧第一视觉锚点，而不是只比字幕大一两倍。
- 优先使用两人之间、墙面或桌面上方的真实负空间；保护脸、嘴和手势，但不能靠缩小到标签尺寸解决遮挡。
- 底部另有字幕时，读取 `../rules/frame-caption-safe-zones.md`：1920x1080 通用横屏 profile 使用底部 180px UI 带，大字和身份条必须位于字幕实际边界框之上；其他画幅按当前 profile 解析，不能继续沿用模糊区间。
- 明亮访谈从肤色、服装和环境取色。用奶油白高光、浅暖渐变、同色短挤出和柔影建立体积；粗黑边、深砖红和绿色光效不是默认答案。
- 数字/关键词可用原位放大、短超调和衰减震动；不要让延迟出现的大字从已经显示的铺垫文字中穿过。

## QA

- 抽取铺垫帧、核心词前一帧、首次可见帧和稳定帧。
- 检查核心词在真实起音前不可见，首次可见帧与声音落点属于同一个 beat。
- 检查脸、嘴、手势和字幕安全区，大字稳定帧必须完整可读。
- 从最终 MP4 检查，不用设计稿或单独 overlay 代替。
