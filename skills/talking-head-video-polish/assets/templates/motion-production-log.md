# Motion Production Log

## 1. Source Lock

- Locked narration:
- Narration version/hash:
- Final voice master:
- Audio truth SHA-256:
- Audio duration/sample rate:
- Supersedes audio hash:
- Timing artifacts regenerated at:
- Alignment SRT:
- Word timestamps JSON:
- Beat Sheet:
- Asset Manifest:

## 2. Timing and Beat Sheet Receipt

| Scene | Intent/source line | Start-End | Locked narration | Main information | Landing keyword/time | Reveal policy | Component | SFX cue | QA |
|---|---|---|---|---|---|---|---|---|---|

### 2.1 Script-to-picture coverage

| Intent ID | Original script/visual requirement | Must keep / replaceable form | Final scene | Evidence | QA window | Covered / changed / dropped | Reason |
|---|---|---|---|---|---|---|---|

### 2.2 Edit-gap receipt

| Window | Cause | Dialogue gap | Intended sound/BGM | Visible action | Approved duration | Probe | Result |
|---|---|---:|---|---|---:|---|---|

`Cause` 只取 `natural-breath / approved-montage / narrative-pause / final-hold / accidental-silence`；没有对应窗口时写 `N/A`。

### 2.3 Safe-area receipt

- Canvas/aspect:
- Safe-area profile:
- Action/text/UI bounds:
- Platform-specific unsafe regions and evidence:
- Subject masks (face/mouth/hands):
- Caption bounding box at longest frame:
- Debug overlay path:
- Final encoded frame probes:
- Violations/fixes:
- Verdict: pass / fail

## 3. Asset and API Receipt

| Asset | Source/provider | Prompt or origin | Retry | Fallback | License | Path | QA |
|---|---|---|---:|---|---|---|---|

## 4. Sound Receipt

| Cue | Keyword/time | Visible action | Source/license | Gain | Listening probe | Result |
|---|---|---|---|---:|---|---|

### 4.1 CTA receipt

- Spoken CTA text:
- Voice source and source range:
- Same-speaker approval:
- Join fade/padding:
- Local loudness/true peak:
- Final word timestamp:
- Spoken actions only:
- Final picture/BGM hold:

项目没有 CTA 时整节写 `N/A`；存在 CTA 时以上字段全部必填，`Spoken actions only` 必须是最终原声里真实说出的动作词数组。

## 5. Decision Receipts

### DR-001

- Scene/component:
- Evidence:
- Decision:
- Alternatives rejected:
- Action:
- Verification:
- Reusable candidate:
- Promotion target: project-only / component / style / QA

## 6. Render Records

| Version | Command/workbench | Duration | Resolution/FPS | Audio | Decode | Frame probes | Result |
|---|---|---:|---|---|---|---|---|

## 7. Final Audits

- [ ] Locked narration text unchanged and in order
- [ ] Final audio is the timing source
- [ ] Every timing artifact records the current audio truth hash
- [ ] Keyword visuals use word-level timing
- [ ] Script-to-picture coverage has no unexplained dropped intent
- [ ] Progressive lists reveal no future item before its landing word
- [ ] Every edit-created dialogue gap is declared and has intentional sound/visual treatment
- [ ] Every readable fact is authorized by the source
- [ ] Safe-area profile and resolved pixel bounds are recorded
- [ ] Longest caption, CTA, key text, evidence and subject masks pass final-frame bounds checks
- [ ] Animated paths do not cross face, caption, platform UI or evidence-critical regions
- [ ] Every SFX is paired with a visible action
- [ ] Final MP4 fully decodes
- [ ] Required frame and listening probes pass
- [ ] CTA voice, subtitle, visible actions and final hold match the approved spoken source
- [ ] Known limitations are stated

## 8. Component Postmortem

| Candidate | Repeated use | Stable props | Fallback proven | QA proven | Promote? | Target |
|---|---:|---|---|---|---|---|

## 9. Skill Promotion Summary

- Project-only facts retained:
- Rules promoted:
- Style tokens promoted:
- Components promoted:
- Rejected promotions and reason:
