# 通义听悟 SRT 桥接流程

通义听悟只作为第三方句段级校对来源。不要保存账号 Cookie、浏览器存储或接口密钥，
不要把网页导出的 SRT 冒充逐词时间戳。

## 推荐闭环

1. 从 Eagle 定位源视频；在独立项目工作目录创建 `edit/asr-router/`。
2. 先运行本地 Whisper + 豆包：

   ```bash
   python3 skills/talking-head-video-polish/scripts/asr_router.py \
     "/absolute/source.mp4" \
     --outdir "/absolute/project/edit/asr-router"
   ```

3. 使用当前已登录的 Chrome 打开听悟。上传是向第三方传输媒体：只有用户已经明确指定
   该文件和听悟作为目的地时才执行；遇到验证码、重新登录或授权提示时交还用户。
4. 等待听悟完成，下载 `.srt` 到项目工作目录。浏览器步骤失败时保留本地/豆包结果，
   不循环刷新，不读取 Cookie 或本地存储。
5. 导入并对照：

   ```bash
   python3 skills/talking-head-video-polish/scripts/tingwu_srt_bridge.py \
     "/absolute/downloaded.srt" \
     --outdir "/absolute/project/edit/asr-router/tingwu" \
     --media "/absolute/source.mp4" \
     --source-url "https://tingwu.aliyun.com/doc/transcripts/..." \
     --compare-json "/absolute/project/edit/asr-router/local/video-use-transcript.json" \
     --compare-json "/absolute/project/edit/asr-router/doubao/video-use-transcript.json"
   ```

6. 只人工复核 `tingwu.comparison.md` 中的低相似度句段。业务词以用户确认文本和音频为
   准；时间边界以真实音频、逐词 ASR 和波形为准。
7. 最终交付至少保留：
   - `tingwu.normalized.srt`
   - `tingwu.segment-transcript.json`
   - `tingwu.comparison.json`
   - `tingwu.comparison.md`
   - 本地/豆包原始与规范化结果
8. 将最终 SRT 重新导入 Eagle，并在备注中记录源视频 item ID、听悟文档链接、本地
   对照路径、媒体 hash、人工复核状态和使用记录。

## 失败与恢复

- 听悟仍在处理：记录文档 URL，稍后从第 4 步继续，不重复上传。
- Chrome 无法控制该页面：保留页面给用户手动下载 SRT，随后从第 5 步继续。
- 只有听悟 SRT：允许生成句段字幕和内容理解底稿，但不得声明可做逐词剪点。
- 媒体 hash 改变：旧听悟、本地、豆包结果全部标记过期，重新转写。
- SRT 超出媒体时长、时间倒序或存在空字幕：桥接脚本拒绝或报警，不静默修正。
