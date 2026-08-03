---
name: eagle-shot-library
description: "把 Eagle 素材库整理成可持续复用的个人镜头库。用户提到“整理 Eagle”“以后视频都放 Eagle”“把完整视频拆成一个动效一段”“镜头复刻价值评分”“把复刻结果写回镜头库”“迁移后删除原文件”时使用。本 Skill 负责素材入库、哈希验收、分类标签、单镜头拆解、复刻评分、代码化交接和回写；不替代 video-use 的真实剪辑渲染，也不把 Eagle 当代码仓库。"
---

# Eagle 镜头库

把 Eagle 作为视频素材真源，把版本化仓库作为镜头代码真源。镜头库不是“视频都
堆在一个地方”，而是一条可循环的资产生产线：

`完整视频 → 单动效切片 → 复刻价值评分 → 代码化复刻 → 预览验收 → 写回 Eagle → 后续优先复用`

## 先判断用户处在哪一段

| 用户意图 | 本 Skill 的动作 | 下游 |
|---|---|---|
| “把视频放进 Eagle” | 导入、校验、分类、标注 | 无 |
| “整理我现在的 Eagle” | 只读盘点后建立目录和标签骨架 | Eagle API + 必要的界面操作 |
| “把这个视频拆成镜头” | 一个动效一个片段，保留来源和时间码 | `video-use` / FFmpeg |
| “哪些值得复刻” | 按复用价值评分，不按单纯好看评分 | 高分候选进入复刻 |
| “把这个镜头复刻出来” | 生成镜头卡和工程交接 | `video-shotcraft` 或 Remotion 工作台 |
| “迁完了，原文件能删吗” | 四重校验后移入系统废纸篓 | 不永久删除 |
| “后续做视频优先用我的镜头” | 先检索已有镜头卡，再决定新建 | `talking-head-video-polish` |

## 两个真源，不能混

- **Eagle 是素材真源**：原视频、参考视频、单镜头切片、字幕、音频、缩略图、
  评分、标签、来源和复刻状态。
- **Git 仓库是代码真源**：Remotion/HyperFrames 组件、镜头卡、测试、预览、
  版本和变更历史。
- Eagle 备注可以保存代码路径、commit 和镜头卡 slug，但不要把可执行工程塞进
  `.library/images/*.info`。
- 真实剪辑产物仍遵守 `video-use`：写到素材项目的 `edit/`，不写进本 Skill。

## Phase 0：只读盘点

先运行：

```bash
python3 scripts/eagle_library.py inventory
```

确认当前打开的 Eagle 库路径、素材数、已有目录、未分类数和未打标签数。Eagle
未运行或打开了错误的库时停止，不直接编辑 `.library` 内的 JSON。

盘点时为每个素材记录：

- Eagle item ID、名称、类型、时长和尺寸；
- 当前目录、标签、评分和备注；
- 是否已有配套字幕/音频/源视频；
- 是否只是课程/方法参考，还是可拆解的镜头来源；
- 内容尚未看过时标记 `状态/待识别`，不要从文件名臆测主题。
- 视频备注是否包含资产身份、内容摘要、背景来源、用途、作品属性、发布状态、
  处理状态、关联资产、使用记录、版权与复用、下一步；缺失字段要列入补齐清单。

目录和标签规则见 [references/taxonomy.md](references/taxonomy.md)。

## Phase 1：建立目录骨架

先预演，再应用：

```bash
python3 scripts/eagle_library.py bootstrap-folders
python3 scripts/eagle_library.py bootstrap-folders --apply
```

脚本只调用 Eagle 官方本地 API。已有同名路径会复用，不重复创建。

目录表示资产生命周期，标签表示可交叉检索的属性。不要把风格、用途、能量、
状态全部做成文件夹，否则一个镜头只能被放进一条僵硬路径。

## Phase 2：导入与迁移验收

### 常规导入不要重复查 API 文档

新文件批量入库统一使用脚本封装，不要每次临时拼
`/api/item/addFromPath(s)` 请求：

```bash
python3 scripts/eagle_library.py import-items /absolute/import.json
python3 scripts/eagle_library.py import-items /absolute/import.json --apply
```

清单优先写可读的 `folder_path`，脚本负责解析当前库的 folder ID、过滤允许字段、
调用官方 API，并在导入后检查 item、目录、大小、SHA-256 和 `ffprobe`。清单格式、
封装端点和失败恢复见
[references/eagle-api-contract.md](references/eagle-api-contract.md)。

只有 Eagle 返回未覆盖错误、客户端升级后集成验证失败，或需求超出当前封装时，
才重新查官方文档并同步更新参考页和测试。正常导入只运行脚本。

### 新素材默认流程

1. 准备包含 `folder_path`、绝对 `path`、名称、标签、备注和可选星级的导入清单。
2. 先运行 `import-items` 预演，确认目标库、目录和文件探测结果。
3. 增加 `--apply` 导入；脚本读取新 item 并自动完成大小、SHA-256、目录和媒体探测
   验收。
4. 给条目添加 `资产类型/*`、`状态/*`、`来源/*`、`作品属性/*` 标签，并按
   备注模板填写完整履历；未知字段写 `待确认`，不留空、不猜测。
5. 只有四项全部通过，才允许清理原文件：
   - Eagle item 存在；
   - 字节大小一致；
   - SHA-256 一致；
   - Eagle 副本通过媒体探测。

校验命令：

```bash
python3 scripts/eagle_library.py verify-duplicate \
  --source "/absolute/path/source.mp4" \
  --item-id EAGLE_ITEM_ID
```

用户明确要求清理且结果为 `safe_to_trash: true` 时，才增加
`--trash-source`。脚本只移入 macOS 废纸篓，遇到同名文件会生成不冲突的新名称；
不使用 `rm`，不清空废纸篓。

### 长期约定

当用户说“以后所有视频都往 Eagle 放”，把 Eagle 设为素材真源，但不要让生产工具
直接在 `.library/images` 内渲染或改写。工作方式是：

`Eagle 导出/定位源素材 → 项目 edit/ 执行 → 成片和高价值镜头重新导入 Eagle`

### 每个视频的身份必须明确

- `作品属性/自有发布作品`：备注写平台、发布日期、发布链接和使用记录；
- `作品属性/自有未发布作品`：写目标渠道和当前制作阶段，发布后回写；
- `作品属性/外部参考作品`：写作者/账号、来源链接和仅供参考的版权边界；
- `作品属性/课程方法资料`：写学习主题以及将落实到哪个流程或 Skill；
- `作品属性/原始拍摄素材`：写拍摄背景、所属项目、人物授权和预期用途。

具体字段和可省略规则见 [references/taxonomy.md](references/taxonomy.md)。

## Phase 3：一个动效一段地拆解

完整视频不是镜头库条目。先建立拆解清单：

| 字段 | 说明 |
|---|---|
| source_item_id | Eagle 原视频 ID |
| source_timecode | 原片起止时间 |
| shot_slug | 稳定英文 slug |
| 一句话作用 | 这个镜头解决什么表达问题 |
| 动效边界 | 动作开始、信息落定、呼吸结束 |
| 画面组成 | 人物、录屏、文字、图表、装饰 |
| 候选标签 | 内容形态、镜头功能、能量 |

切片原则：

- 一个片段只保留一个主导动效或一个完整动作弧；
- 切点覆盖动作的 anticipation、主动作、落定和必要 hold；
- 不为了数量把连续动作切碎；
- 保留原片 item ID 和时间码，禁止无来源切片；
- 原视频永远保留，拆解产物新增导入，不覆盖源素材。

实际切片交给 `video-use`/FFmpeg，并在项目 `edit/shot-library-ingest/<source_slug>/`
生成。切片完成后导入 `30-镜头候选/待评分`。

## Phase 4：复刻价值评分

评分衡量“以后是否值得复用”，不是“这条视频好不好看”。对每个候选按
[references/scoring-rubric.md](references/scoring-rubric.md) 评估：

- 表达复用性；
- 视觉结构清晰度；
- 技术可复刻性；
- 参数化空间；
- 与已有镜头的差异度；
- 来源与版权风险。

Eagle 星级映射：

| 星级 | 等级 | 处理 |
|---|---|---|
| 5 | S | 优先复刻，进入本轮 |
| 4 | A | 高价值，排入待办 |
| 3 | B | 有具体项目再复刻 |
| 2 | C | 小众参考，暂不复刻 |
| 1 | 归档 | 仅留来源，不投入开发 |

课程、字幕、原始音频等非镜头候选不打复刻星级。

## Phase 5：代码化复刻

先检索现有镜头库，不要重新造：

1. 搜索用户自己的镜头卡和组件；
2. 搜索 `video-shotcraft` Gallery/卡名；
3. 搜索当前项目的 Remotion/HyperFrames 组件；
4. 只有没有合适实现时才新建。

`video-shotcraft` 适合产品 UI、2.5D 页面运镜、卡点动效和产品宣传片。它的
“镜头卡 + demo 源码 + 动态 Gallery + 最终 QA”结构值得直接借鉴，但它不是 Eagle
入库工具，也不替代真实素材拆解。边界见
[references/video-shotcraft-routing.md](references/video-shotcraft-routing.md)。

每个已复刻镜头至少包含：

```text
<shot_slug>/
├── shot-card.md
├── preview.mp4
├── src/
├── source.json
└── verify/
```

`source.json` 必须记录 Eagle item ID、原片时间码、来源 URL（如有）、复刻方式、
代码 commit 和授权备注。

## Phase 6：验收与写回

验收至少检查：

- 预览能渲染，首尾没有黑帧或截断；
- 动作语义和参考镜头一致，不只“看起来会动”；
- 文本、颜色、素材可参数化；
- 没有敏感数据或未经授权的品牌素材；
- 镜头卡说明了适用场景、能量、建议时长和已知坑；
- Eagle 候选条目已写回状态、星级、镜头卡路径、commit 和预览位置。
- Eagle 备注已追加本次使用记录；若形成发布作品，已回写发布平台、日期和链接。

写回后把标签从 `状态/待复刻` 更新为 `状态/已复刻` 或 `状态/已验证`。Eagle
目录调整优先在应用界面完成；公开 API 不支持的文件夹归属动作，不要通过手改
`metadata.json` 绕过。

## Phase 7：后续视频优先复用

做分镜或包装前，先用“表达目的 + 内容形态 + 能量 + 时长”检索：

```text
这段要解释三个要点
→ 内容形态/要点卡片 + 镜头功能/解释 + 能量/中
→ 先返回已有镜头卡
→ 没有合适结果才新建
```

镜头匹配交给本 Skill；实际时间线、字幕、音频和渲染仍交给
`talking-head-video-polish → video-use`。

## 输出格式

每次执行结束都给出：

```markdown
## 本次入库
- 新增/更新条目：
- 保留原始来源：
- 已移入废纸篓的重复源文件：

## 镜头候选
| 镜头 | 时间码 | 星级 | 状态 | 下一步 |

## 代码化交接
- 已复用镜头：
- 待复刻镜头：
- 镜头卡/组件位置：

## 验证
- Eagle API：
- SHA-256：
- ffprobe：
- 待人工确认：
```

## 硬边界

- 不直接编辑 Eagle 的 `metadata.json`、`tags.json`、`mtime.json` 或 `.info` 结构。
- 不在哈希未一致时删除迁移源文件。
- 不永久删除素材；只在用户明确要求且校验通过时移入系统废纸篓。
- 不把外部参考视频当成可公开再发布素材；复刻的是运动语法和结构。
- 不让镜头库取代内容判断：先确定这段话要表达什么，再选镜头。
- 不复制完整第三方工作台造成第二真源；用路径、版本或上游仓库引用。
