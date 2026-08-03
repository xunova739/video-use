# Eagle 本地 API 契约

本页是 `eagle-shot-library` 的稳定执行契约。正常入库不要每次重新搜索 Eagle
官方文档；优先运行 `scripts/eagle_library.py`，让脚本负责请求格式、目录解析和
导入验收。

仅在以下情况重新查官方文档并更新本页与测试：

- Eagle 返回脚本未识别的字段或错误；
- `/api/item/addFromPaths`、`/api/item/info`、`/api/item/update` 的行为与测试
  契约不一致；
- 新需求超出当前封装，例如移动既有条目、切换库或删除条目；
- Eagle 客户端升级后，现有命令的集成验证失败。

官方入口：

- <https://api.eagle.cool/item/add-from-paths>
- <https://api.eagle.cool/item/info>
- <https://api.eagle.cool/item/update>

## 日常批量导入

准备清单：

```json
{
  "folder_path": "30-镜头候选/高复刻价值",
  "items": [
    {
      "path": "/absolute/edit/shot-a.mp4",
      "name": "shot-a｜镜头说明",
      "tags": [
        "作品属性/单镜头资产",
        "资产类型/动效切片",
        "状态/待复刻"
      ],
      "annotation": "完整 Eagle 备注",
      "star": 5
    }
  ]
}
```

先预演，再应用：

```bash
python3 scripts/eagle_library.py import-items /absolute/import.json
python3 scripts/eagle_library.py import-items /absolute/import.json --apply
```

必须设置目标目录。优先使用 `folder_path`，不要在任务提示或长期文档里硬编码
Eagle folder ID；未知素材使用 `00-收件箱`。脚本会通过 `/api/folder/list` 把可读
路径解析为当前库的 ID。

## 脚本封装的请求

批量导入固定调用：

```text
POST /api/item/addFromPaths
Content-Type: application/json

{
  "items": [
    {
      "path": "/absolute/path",
      "name": "display name",
      "website": "optional source URL",
      "annotation": "optional note",
      "tags": ["optional tags"],
      "star": 1
    }
  ],
  "folderId": "resolved folder ID"
}
```

`items[]` 当前允许传入：

- `path`：必填，绝对路径，且必须位于当前 `.library` 外；
- `name`：必填，Eagle 中显示的名称；
- `website`：可选，来源链接；
- `annotation`：可选，资产履历；
- `tags`：可选，字符串数组；
- `star`：可选，1–5；
- `modificationTime`：可选，原始修改时间。

脚本拒绝把未知字段透传给 Eagle，避免拼写错误被静默忽略。

## 导入后验收

`--apply` 不是“请求成功就结束”。脚本拿到新 item ID 后继续检查：

1. `/api/item/info` 能读取新条目；
2. 名称、标签、备注、星级和来源链接与清单一致；
3. Eagle 副本字节大小与源文件一致；
4. Eagle 副本 SHA-256 与源文件一致；
5. 视频和音频的源文件、Eagle 副本都通过 `ffprobe`；
6. 新条目确实位于目标目录。

字幕、JSON、Markdown 等非媒体文本不运行 `ffprobe`，但仍检查大小、SHA-256、
item ID 和目录。

Eagle 在复制文件和生成缩略图时可能短暂拒绝 `/api/item/info`，尤其是连续导入视频
或高分辨率图片时。脚本对新 item 使用有上限的指数退避：从 0.2 秒开始，单次最多
等待 1 秒，总计最多约 37 秒。只有 item 与媒体副本在期限内仍不可读才判为失败；
不得因为一次瞬时断连就重复导入。

如果请求成功但验收失败，脚本返回非零状态并保留新 item ID 供排查；不要自动删除
条目，也不要手改 `.library/images/*.info` 或元数据 JSON。

## 元数据更新与边界

- 更新标签、备注和星级：继续使用 `apply-manifest`，内部调用
  `POST /api/item/update`。
- 导入新文件并直接指定目录：使用 `import-items`，内部调用
  `POST /api/item/addFromPaths`。
- 既有条目的目录移动没有纳入当前脚本契约；使用 Eagle 界面，不通过手改元数据
  绕过。
- 清理库外重复源文件：只有 `verify-duplicate` 返回
  `safe_to_trash: true` 且用户明确要求时才使用 `--trash-source`。
