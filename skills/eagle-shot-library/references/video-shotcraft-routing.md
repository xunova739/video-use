# video-shotcraft 的参考边界

官方入口：

- Repository: https://github.com/Vincentwei1021/video-shotcraft
- Gallery: https://vincentwei1021.github.io/video-shotcraft/

## 值得复用的结构

- 镜头配方卡：用途、能量、建议时长、参数、已知坑；
- 动态 Gallery：按名称、用途、能量和样式检索；
- 卡片与准确 demo 源码一一对应；
- 完整模板与单镜头模式分开；
- 从产品理解、镜头映射、实现到独立终检的阶段化流程。

## 什么时候直接路由给它

- Web/桌面产品宣传片；
- 真实页面截图、2.5D 页面运镜；
- 用户点名 Gallery 卡名；
- 需要 Remotion 产品 UI 动效镜头。

## 什么时候仍由 eagle-shot-library 负责

- 把现有视频导入 Eagle；
- 把长视频拆成一个动效一段；
- 复刻价值评分；
- 迁移后哈希校验与源文件清理；
- 把镜头来源、状态、评分和代码位置写回 Eagle。

## 组合方式

```text
Eagle 候选镜头
→ eagle-shot-library 评分
→ 在 video-shotcraft Gallery 查等价运动语法
→ 有卡：读取卡 + 准确 demo 后适配
→ 无卡：进入 Remotion/HyperFrames 新建
→ 预览验收
→ 写回 Eagle
```

不要复制整个第三方仓库到 Eagle，也不要只抄卡名凭印象重写。若正式使用其源码、
音频或模板，先检查仓库许可证、音频归属和 Remotion 许可要求。

